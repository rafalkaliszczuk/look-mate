import subprocess
from pathlib import Path

import pytest

from look_mate.git_inputs import GitInputError, read_git_inputs


def git(root: Path, *args: str) -> bytes:
    result = subprocess.run(["git", *args], cwd=root, capture_output=True, check=True)
    return result.stdout


def init_repo(root: Path) -> None:
    root.mkdir(parents=True, exist_ok=True)
    git(root, "init", "-q")
    git(root, "config", "user.name", "Look Mate tests")
    git(root, "config", "user.email", "look-mate-tests@example.invalid")


def commit_all(root: Path, message: str) -> str:
    git(root, "add", "--all")
    git(root, "commit", "-qm", message)
    return git(root, "rev-parse", "HEAD").decode().strip()


def by_paths(inputs):
    return {
        (change.baseline.path, change.working_tree.path): change
        for change in inputs.changes
    }


def working_snapshot(root: Path) -> dict[str, bytes]:
    return {
        path.relative_to(root).as_posix(): path.read_bytes()
        for path in root.rglob("*")
        if ".git" not in path.relative_to(root).parts
        and path.is_file()
        and not path.is_symlink()
    }


def test_reads_changed_paths_from_base_to_working_tree_without_mutation(tmp_path):
    repo = tmp_path / "repo"
    init_repo(repo)
    views = repo / "views"
    views.mkdir()
    (views / "modified.view.lkml").write_text("view: modified {\n  label: old\n}\n")
    (views / "deleted.view.lkml").write_text("view: deleted {}\n")
    (views / "rename-old.view.lkml").write_text("view: renamed {}\n")
    (views / "partial.view.lkml").write_text("view: partial {\n  label: before\n}\n")
    (views / "unchanged.view.lkml").write_text("view: unchanged {}\n")
    (repo / "README.md").write_text("before\n")
    baseline_sha = commit_all(repo, "baseline")

    modified = views / "modified.view.lkml"
    modified.write_text("view: modified {\n  label: staged\n}\n")
    git(repo, "add", "views/modified.view.lkml")
    modified.write_text("view: modified {\n  label: final working tree\n}\n")
    (views / "deleted.view.lkml").unlink()
    git(repo, "mv", "views/rename-old.view.lkml", "views/renamed.view.lkml")

    partial = views / "partial.view.lkml"
    partial.write_text("view: partial {\n  label: staged\n}\n")
    git(repo, "add", "views/partial.view.lkml")
    partial.write_text("view: partial {\n  label: final working tree\n}\n")
    (views / "new.view.lkml").write_text("view: new {}\n")
    (repo / "README.md").write_text("after\n")
    (repo / "notes.txt").write_text("not LookML\n")

    staged_index_before = git(repo, "ls-files", "--stage", "-z")
    staged_diff_before = git(repo, "diff", "--cached", "--binary")
    status_before = git(repo, "status", "--porcelain=v1", "-z")
    working_before = working_snapshot(repo)

    inputs = read_git_inputs(repo)

    assert inputs.root == repo.resolve()
    assert inputs.base_ref == "HEAD"
    assert inputs.base_sha == baseline_sha
    changes = by_paths(inputs)
    assert set(changes) == {
        ("views/modified.view.lkml", "views/modified.view.lkml"),
        ("views/deleted.view.lkml", None),
        ("views/rename-old.view.lkml", "views/renamed.view.lkml"),
        ("views/partial.view.lkml", "views/partial.view.lkml"),
        (None, "views/new.view.lkml"),
    }
    assert changes[
        ("views/modified.view.lkml", "views/modified.view.lkml")
    ].working_tree.text == ("view: modified {\n  label: final working tree\n}\n")
    assert changes[
        ("views/partial.view.lkml", "views/partial.view.lkml")
    ].baseline.text == ("view: partial {\n  label: before\n}\n")
    assert changes[
        ("views/partial.view.lkml", "views/partial.view.lkml")
    ].working_tree.text == ("view: partial {\n  label: final working tree\n}\n")
    renamed = changes[("views/rename-old.view.lkml", "views/renamed.view.lkml")]
    assert renamed.kind == "renamed"
    assert renamed.rename_similarity == 100
    assert not renamed.rename_uncertain
    assert [
        (change.baseline.path or change.working_tree.path or "")
        for change in inputs.changes
    ] == sorted(
        change.baseline.path or change.working_tree.path or ""
        for change in inputs.changes
    )

    assert git(repo, "ls-files", "--stage", "-z") == staged_index_before
    assert git(repo, "diff", "--cached", "--binary") == staged_diff_before
    assert git(repo, "status", "--porcelain=v1", "-z") == status_before
    assert working_snapshot(repo) == working_before


def test_marks_nonidentical_git_rename_matches_uncertain(tmp_path):
    repo = tmp_path / "repo"
    init_repo(repo)
    old = repo / "views" / "old.view.lkml"
    old.parent.mkdir()
    old.write_text(
        "view: renamed {\n" + "\n".join(f"  label: row{i}" for i in range(10)) + "\n}\n"
    )
    commit_all(repo, "baseline")

    new = repo / "views" / "new.view.lkml"
    git(repo, "mv", "views/old.view.lkml", "views/new.view.lkml")
    new.write_text(new.read_text().replace("label: row9", "label: changed"))

    inputs = read_git_inputs(repo)

    assert len(inputs.changes) == 1
    change = inputs.changes[0]
    assert change.kind == "renamed"
    assert change.baseline.path == "views/old.view.lkml"
    assert change.working_tree.path == "views/new.view.lkml"
    assert change.rename_similarity is not None
    assert change.rename_similarity < 100
    assert change.rename_uncertain


def test_explicit_base_ref_is_resolved_once_to_commit_sha(tmp_path):
    repo = tmp_path / "repo"
    init_repo(repo)
    view = repo / "view.lkml"
    view.write_text("view: sample { label: base }\n")
    base_sha = commit_all(repo, "baseline")
    view.write_text("view: sample { label: candidate }\n")
    commit_all(repo, "candidate")

    inputs = read_git_inputs(repo, base_ref="HEAD~1")

    assert inputs.base_ref == "HEAD~1"
    assert inputs.base_sha == base_sha
    assert inputs.changes[0].baseline.text == "view: sample { label: base }\n"
    assert inputs.changes[0].working_tree.text == "view: sample { label: candidate }\n"


def test_exposes_baseline_and_working_tree_config_candidates(tmp_path):
    repo = tmp_path / "repo"
    init_repo(repo)
    config = repo / "lookmate.toml"
    config.write_text("[rules.V003]\nenabled = true\n")
    commit_all(repo, "baseline")
    config.write_text("[rules.V003]\nenabled = false\n")

    inputs = read_git_inputs(repo)

    by_config = {item.path: item for item in inputs.config_files}
    assert by_config["lookmate.toml"].baseline.text == "[rules.V003]\nenabled = true\n"
    assert (
        by_config["lookmate.toml"].working_tree.text
        == "[rules.V003]\nenabled = false\n"
    )
    assert by_config["pyproject.toml"].baseline.path is None
    assert by_config["pyproject.toml"].working_tree.path is None


def test_exposes_nearest_parent_config_as_shared_external_input(tmp_path):
    repo = tmp_path / "repo"
    init_repo(repo)
    parent_config = tmp_path / "lookmate.toml"
    parent_config.write_text("[rules.V003]\nenabled = false\n")
    (repo / "view.lkml").write_text("view: sample {}\n")
    commit_all(repo, "baseline")

    inputs = read_git_inputs(repo)

    parent = next(
        item for item in inputs.config_files if item.path == "../lookmate.toml"
    )
    assert parent.source == "outside_repository"
    assert parent.baseline.path == "../lookmate.toml"
    assert parent.baseline.text == "[rules.V003]\nenabled = false\n"
    assert parent.working_tree == parent.baseline


def test_exposes_config_in_requested_repository_subdirectory(tmp_path):
    repo = tmp_path / "repo"
    init_repo(repo)
    subproject = repo / "subproject"
    subproject.mkdir()
    config = subproject / "lookmate.toml"
    config.write_text("[rules.V003]\nenabled = false\n")
    (subproject / "view.lkml").write_text("view: sample {}\n")
    commit_all(repo, "baseline")

    inputs = read_git_inputs(subproject)

    nested = next(
        item for item in inputs.config_files if item.path == "subproject/lookmate.toml"
    )
    assert nested.source == "repository"
    assert nested.baseline.text == "[rules.V003]\nenabled = false\n"
    assert nested.working_tree.text == "[rules.V003]\nenabled = false\n"


def test_reads_staged_addition_from_working_tree(tmp_path):
    repo = tmp_path / "repo"
    init_repo(repo)
    (repo / "README.md").write_text("baseline\n")
    commit_all(repo, "baseline")
    view = repo / "new.view.lkml"
    view.write_text("view: sample {}\n")
    git(repo, "add", "new.view.lkml")

    inputs = read_git_inputs(repo)

    assert len(inputs.changes) == 1
    change = inputs.changes[0]
    assert change.kind == "added"
    assert change.baseline.path is None
    assert change.working_tree.path == "new.view.lkml"
    assert change.working_tree.text == "view: sample {}\n"


def test_reports_unreadable_working_tree_content(tmp_path):
    repo = tmp_path / "repo"
    init_repo(repo)
    view = repo / "view.lkml"
    view.write_text("view: sample {}\n")
    commit_all(repo, "baseline")
    view.write_bytes(b"\xff")

    inputs = read_git_inputs(repo)

    assert inputs.changes[0].working_tree.path == "view.lkml"
    assert inputs.changes[0].working_tree.text is None
    assert "Cannot decode working-tree content" in inputs.changes[0].working_tree.error


def test_reports_missing_base_commit(tmp_path):
    repo = tmp_path / "empty"
    init_repo(repo)

    with pytest.raises(GitInputError, match="Cannot resolve base ref 'HEAD'"):
        read_git_inputs(repo)


def test_reports_git_failure_outside_repository(tmp_path):
    outside = tmp_path / "not-a-repository"
    outside.mkdir()

    with pytest.raises(
        GitInputError, match="Git failed while finding the repository root"
    ):
        read_git_inputs(outside)
