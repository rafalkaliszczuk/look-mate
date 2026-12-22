"""Read baseline and working-tree inputs for a local Git comparison.

This module is deliberately read-only. It does not update the index, checkout
files, or decide how diagnostics from the two inputs should be compared.
"""

from __future__ import annotations

import os
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Literal


class GitInputError(RuntimeError):
    """The repository or selected Git baseline could not be inspected."""


@dataclass(frozen=True)
class GitFileInput:
    """One side of an input pair; ``path=None`` means the file is absent."""

    path: str | None
    text: str | None
    error: str | None = None

    @property
    def available(self) -> bool:
        return self.path is not None and self.text is not None and self.error is None


@dataclass(frozen=True)
class GitInputChange:
    """A changed LookML path and its baseline and working-tree contents."""

    kind: Literal["added", "modified", "deleted", "renamed", "untracked"]
    baseline: GitFileInput
    working_tree: GitFileInput
    rename_similarity: int | None = None

    @property
    def rename_uncertain(self) -> bool:
        """Whether Git detected this rename using a non-identical content match."""

        return self.kind == "renamed" and self.rename_similarity != 100


@dataclass(frozen=True)
class GitConfigInput:
    """Config candidate content from both comparison inputs."""

    path: str
    baseline: GitFileInput
    working_tree: GitFileInput
    source: Literal["repository", "outside_repository"] = "repository"


@dataclass(frozen=True)
class GitInputs:
    """A resolved baseline and deterministic changed-file input snapshot."""

    root: Path
    base_ref: str
    base_sha: str
    changes: tuple[GitInputChange, ...]
    config_files: tuple[GitConfigInput, ...]


def _decode(data: bytes, side: str, path: str) -> GitFileInput:
    try:
        return GitFileInput(path=path, text=data.decode("utf-8"))
    except UnicodeDecodeError as error:
        return GitFileInput(
            path=path,
            text=None,
            error=f"Cannot decode {side} content for {path!r} as UTF-8: {error}",
        )


def _run_git(
    cwd: Path, args: list[str], *, operation: str, check: bool = True
) -> subprocess.CompletedProcess[bytes]:
    try:
        result = subprocess.run(
            ["git", *args],
            cwd=cwd,
            capture_output=True,
            check=False,
        )
    except OSError as error:
        raise GitInputError(f"Cannot run Git while {operation}: {error}") from error

    if check and result.returncode:
        detail = result.stderr.decode("utf-8", errors="replace").strip()
        if not detail:
            detail = f"Git exited with status {result.returncode}"
        raise GitInputError(f"Git failed while {operation}: {detail}")
    return result


def _repository_root(repository: Path) -> Path:
    location = repository.expanduser().resolve()
    result = _run_git(
        location,
        ["rev-parse", "--show-toplevel"],
        operation="finding the repository root",
    )
    return Path(os.fsdecode(result.stdout.rstrip(b"\n"))).resolve()


def _resolve_base(root: Path, base_ref: str) -> str:
    if not base_ref or "\0" in base_ref:
        raise GitInputError("The base ref must be a non-empty Git revision.")

    result = _run_git(
        root,
        [
            "rev-parse",
            "--verify",
            "--end-of-options",
            f"{base_ref}^{{commit}}",
        ],
        operation=f"resolving base ref {base_ref!r}",
        check=False,
    )
    if result.returncode:
        detail = result.stderr.decode("utf-8", errors="replace").strip()
        reason = f": {detail}" if detail else ""
        raise GitInputError(f"Cannot resolve base ref {base_ref!r} to a commit{reason}")

    sha = result.stdout.decode("ascii", errors="replace").strip().lower()
    if not sha or any(character not in "0123456789abcdef" for character in sha):
        raise GitInputError(f"Git returned an invalid commit SHA for {base_ref!r}.")
    return sha


def _is_lookml(path: str) -> bool:
    return path.casefold().endswith(".lkml")


def _parse_name_status(output: bytes) -> list[tuple[str, str, str | None, int | None]]:
    """Parse ``git diff --name-status -z`` without treating paths as lines."""

    tokens = output.split(b"\0")
    if tokens and tokens[-1] == b"":
        tokens.pop()

    parsed: list[tuple[str, str, str | None, int | None]] = []
    cursor = 0
    while cursor < len(tokens):
        status = os.fsdecode(tokens[cursor])
        cursor += 1
        if status.startswith(("R", "C")):
            if cursor + 1 >= len(tokens):
                raise GitInputError("Git returned an incomplete rename record.")
            old_path = os.fsdecode(tokens[cursor])
            new_path = os.fsdecode(tokens[cursor + 1])
            cursor += 2
            score_text = status[1:]
            similarity = int(score_text) if score_text.isdigit() else None
            parsed.append(("renamed", old_path, new_path, similarity))
            continue

        if cursor >= len(tokens):
            raise GitInputError("Git returned an incomplete changed-path record.")
        path = os.fsdecode(tokens[cursor])
        cursor += 1
        if status == "A":
            parsed.append(("added", path, None, None))
        elif status == "D":
            parsed.append(("deleted", path, None, None))
        elif status in {"M", "T"}:
            parsed.append(("modified", path, path, None))
        else:
            raise GitInputError(
                f"Git returned an unsupported change status {status!r}."
            )
    return parsed


def _baseline_input(root: Path, base_sha: str, path: str | None) -> GitFileInput:
    if path is None:
        return GitFileInput(path=None, text=None)
    result = _run_git(
        root,
        ["cat-file", "blob", f"{base_sha}:{path}"],
        operation=f"reading baseline file {path!r}",
        check=False,
    )
    if result.returncode:
        detail = result.stderr.decode("utf-8", errors="replace").strip()
        return GitFileInput(
            path=path,
            text=None,
            error=f"Cannot read baseline content for {path!r} from {base_sha}: {detail}",
        )
    return _decode(result.stdout, "baseline", path)


def _working_tree_input(root: Path, path: str | None) -> GitFileInput:
    if path is None:
        return GitFileInput(path=None, text=None)

    candidate = root / Path(path)
    try:
        if candidate.is_symlink():
            raise OSError("symbolic link contents are not read")
        if not candidate.is_file():
            raise OSError("path is not a regular file")
        return _decode(candidate.read_bytes(), "working-tree", path)
    except OSError as error:
        reason = error.strerror or str(error)
        return GitFileInput(
            path=path,
            text=None,
            error=f"Cannot read working-tree content for {path!r}: {reason}",
        )


def _tree_has_path(root: Path, base_sha: str, path: str) -> tuple[bool, str | None]:
    result = _run_git(
        root,
        ["ls-tree", "-z", base_sha, "--", f":(literal){path}"],
        operation=f"checking baseline config {path!r}",
        check=False,
    )
    if result.returncode:
        detail = result.stderr.decode("utf-8", errors="replace").strip()
        return False, f"Cannot inspect baseline config {path!r}: {detail}"

    for record in result.stdout.split(b"\0"):
        if not record:
            continue
        metadata, separator, raw_path = record.partition(b"\t")
        if separator and os.fsdecode(raw_path) == path:
            object_type = metadata.split(b" ")[1] if b" " in metadata else b""
            if object_type == b"blob":
                return True, None
            return False, f"Baseline config {path!r} is not a blob."
    return False, None


def _config_input(root: Path, base_sha: str, path: str) -> GitConfigInput:
    has_baseline, baseline_error = _tree_has_path(root, base_sha, path)
    if baseline_error:
        baseline = GitFileInput(path=path, text=None, error=baseline_error)
    elif has_baseline:
        baseline = _baseline_input(root, base_sha, path)
    else:
        baseline = GitFileInput(path=None, text=None)

    working_path = root / path
    if os.path.lexists(working_path):
        working_tree = _working_tree_input(root, path)
    else:
        working_tree = GitFileInput(path=None, text=None)
    return GitConfigInput(path=path, baseline=baseline, working_tree=working_tree)


def _external_config_inputs(root: Path) -> tuple[GitConfigInput, ...]:
    """Capture the nearest parent config that find_config may use as fallback."""

    for directory in root.parents:
        candidate_paths = tuple(
            directory / name for name in ("lookmate.toml", "pyproject.toml")
        )
        if not any(os.path.lexists(path) for path in candidate_paths):
            continue

        inputs = []
        for candidate in candidate_paths:
            relative_path = Path(os.path.relpath(candidate, root)).as_posix()
            if os.path.lexists(candidate):
                side = _working_tree_input(root, relative_path)
            else:
                side = GitFileInput(path=None, text=None)
            inputs.append(
                GitConfigInput(
                    path=relative_path,
                    baseline=side,
                    working_tree=side,
                    source="outside_repository",
                )
            )
        return tuple(inputs)
    return ()


def _repository_config_inputs(
    root: Path, start_directory: Path, base_sha: str
) -> tuple[GitConfigInput, ...]:
    """Capture config candidates from the requested directory up to Git root."""

    inputs = []
    directory = start_directory
    while True:
        relative_directory = directory.relative_to(root)
        for name in ("lookmate.toml", "pyproject.toml"):
            relative_path = (relative_directory / name).as_posix()
            if relative_path.startswith("./"):
                relative_path = relative_path[2:]
            inputs.append(_config_input(root, base_sha, relative_path))
        if directory == root:
            break
        directory = directory.parent
    return tuple(inputs)


def read_git_inputs(repository: Path | str = ".", base_ref: str = "HEAD") -> GitInputs:
    """Read changed LookML files and root config candidates against a Git ref.

    The baseline is resolved once to a commit SHA. Candidate content comes
    directly from the working tree, including staged and unstaged edits. Git's
    rename score is retained for detected renames; non-identical rename matches
    are marked uncertain and remain unpaired for downstream comparison.

    Config candidates from the requested directory up to Git root come from
    Git and the working tree. The nearest existing parent candidates outside
    the repository are marked as shared by both sides.
    """

    start_directory = Path(repository).expanduser().resolve()
    root = _repository_root(start_directory)
    base_sha = _resolve_base(root, base_ref)

    diff = _run_git(
        root,
        [
            "diff",
            "--no-ext-diff",
            "--no-textconv",
            "--find-renames=50%",
            "--name-status",
            "-z",
            base_sha,
            "--",
        ],
        operation="listing changed paths",
    )
    records = _parse_name_status(diff.stdout)

    untracked = _run_git(
        root,
        ["ls-files", "--others", "--exclude-standard", "-z", "--"],
        operation="listing untracked paths",
    )
    for raw_path in untracked.stdout.split(b"\0"):
        if raw_path:
            path = os.fsdecode(raw_path)
            if _is_lookml(path):
                records.append(("untracked", path, None, None))

    changes: list[GitInputChange] = []
    for kind, old_path, new_path, similarity in records:
        if kind == "renamed":
            if not (_is_lookml(old_path) or _is_lookml(new_path or "")):
                continue
            baseline_path = old_path
            working_path = new_path
        elif kind == "deleted":
            if not _is_lookml(old_path):
                continue
            baseline_path = old_path
            # A directory or other non-file at the old path is an unreadable
            # candidate input, not evidence that the file is absent.
            working_path = old_path if os.path.lexists(root / old_path) else None
        elif kind == "untracked":
            baseline_path = None
            working_path = old_path
        else:
            if not _is_lookml(old_path):
                continue
            baseline_path = old_path if kind != "added" else None
            working_path = old_path

        changes.append(
            GitInputChange(
                kind=kind,  # type: ignore[arg-type]
                baseline=_baseline_input(root, base_sha, baseline_path),
                working_tree=_working_tree_input(root, working_path),
                rename_similarity=similarity,
            )
        )

    changes.sort(
        key=lambda change: (
            change.baseline.path or change.working_tree.path or "",
            change.working_tree.path or "",
            change.kind,
        )
    )
    config_files = _repository_config_inputs(root, start_directory, base_sha)
    config_files += _external_config_inputs(root)
    return GitInputs(
        root=root,
        base_ref=base_ref,
        base_sha=base_sha,
        changes=tuple(changes),
        config_files=config_files,
    )
