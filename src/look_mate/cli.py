import argparse
import os
import stat
import sys
from collections.abc import Iterator
from pathlib import Path

from look_mate.config import ConfigurationError, LookMateConfig, resolve_config
from look_mate.linter import Linter
from look_mate.registry import get_rule_by_code

# ANSI escape codes for colors and formatting
GREEN = "\033[92m"
RED = "\033[91m"
BOLD = "\033[1m"
RESET = "\033[0m"
CYAN = "\033[96m"
YELLOW = "\033[93m"
MAGENTA = "\033[95m"


def _case_insensitive(path: Path) -> bool:
    # A macOS volume can accept different spellings that resolve() preserves.
    alias = path.with_name(path.name.swapcase())
    try:
        return alias.name != path.name and path.samefile(alias)
    except OSError:
        return False


def _is_lookml(path: Path) -> bool:
    return path.name.endswith(".lkml") or (
        path.name.lower().endswith(".lkml") and _case_insensitive(path)
    )


def is_excluded(file_path: Path, patterns: list[str], root_path: Path) -> bool:
    if not patterns:
        return False
    try:
        rel_path = file_path.relative_to(root_path)
    except ValueError:
        rel_path = file_path

    if any(rel_path.match(pattern) for pattern in patterns):
        return True
    folded = Path(str(rel_path).casefold())
    if any(folded.match(pattern.casefold()) for pattern in patterns):
        return _case_insensitive(file_path)
    return False


def _walk_lookml(directory: str) -> Iterator[Path]:
    def raise_error(error: OSError) -> None:
        raise error

    for folder, _, filenames in os.walk(directory, onerror=raise_error):
        parent = Path(folder)
        for name in filenames:
            path = parent / name
            if _is_lookml(path):
                yield path


def collect_files(
    paths: list[str], exclude_patterns: list[str], root_path: Path
) -> tuple[list[Path], bool]:
    """Return unique files and whether any LookML candidates were found."""
    candidates: set[Path] = set()
    for name in paths:
        if stat.S_ISDIR(os.stat(name).st_mode):
            candidates.update(_walk_lookml(name))
        else:
            path = Path(name)
            if not _is_lookml(path):
                raise ValueError(f"Expected a .lkml file or directory: {name}")
            # Explicit paths must be accessible even if excluded from linting.
            if not os.access(path, os.R_OK):
                raise ValueError(f"Cannot read file: {name}")
            candidates.add(path)

    files: dict[tuple[int, int] | Path, Path] = {}
    for path in sorted(candidates):
        info = path.stat()
        if not stat.S_ISREG(info.st_mode):
            raise ValueError(f"Expected a regular file: {path}")
        resolved = path.resolve()
        if not is_excluded(resolved, exclude_patterns, root_path):
            identity = (info.st_dev, info.st_ino) if info.st_ino else resolved
            files.setdefault(identity, path)
    return list(files.values()), bool(candidates)


def _format_config_value(value: object) -> str:
    if isinstance(value, bool):
        return str(value).lower()
    return str(value)


def main() -> int:
    parser = argparse.ArgumentParser(description="LookMate Linter")
    subparsers = parser.add_subparsers(dest="command", help="Commands", required=True)

    # Lint command
    lint_parser = subparsers.add_parser("lint", help="Lint LookML files")
    lint_parser.add_argument(
        "files", nargs="+", help="LookML files or directories to lint"
    )

    # Explain command
    explain_parser = subparsers.add_parser("explain", help="Explain a specific rule")
    explain_parser.add_argument("rule_code", help="Rule code to explain (e.g. D001)")

    args = parser.parse_args()

    if args.command == "explain":
        rule_cls = get_rule_by_code(args.rule_code)
        if not rule_cls:
            print(f"{RED}Unknown rule: {args.rule_code}{RESET}")
            return 1

        # Explanation
        print(
            f"\n{BOLD}{MAGENTA}[{rule_cls.code}]{RESET} {BOLD}{rule_cls.description}{RESET}"
        )
        print("-" * (len(rule_cls.code) + len(rule_cls.description) + 4))
        print(f"\n{rule_cls.explanation}\n")

        # Examples
        print(f"\n{BOLD}{GREEN}Good example:{RESET}")
        print(f"\n{rule_cls.good_example}\n")
        print(f"\n{BOLD}{RED}Bad example:{RESET}")
        print(f"\n{rule_cls.bad_example}\n")

        # Config options
        defaults = LookMateConfig().rules.get(rule_cls.code)
        default_values = defaults.model_dump() if defaults else {}
        activation = default_values.get("enabled", "not configured")
        print("\nActivation policy:")
        print(f"  enabled: {_format_config_value(activation)} (built-in default)")

        if rule_cls.config_options:
            print(f"\n{BOLD}{YELLOW}Config options:{RESET}\n")
            for option, description in rule_cls.config_options.items():
                value = default_values.get(option, "not set")
                print(
                    f"  {option}: {_format_config_value(value)} "
                    f"(built-in default) — {description}"
                )
        return 0

    if args.command == "lint":
        try:
            config = resolve_config()
        except ConfigurationError as error:
            print(f"Configuration error: {error}", file=sys.stderr)
            return 2

        try:
            files_to_lint, found = collect_files(
                args.files, config.exclude, config.project_root
            )
        except OSError as error:
            print(f"Cannot access {error.filename}: {error.strerror}", file=sys.stderr)
            return 2
        except ValueError as error:
            print(f"Invalid input: {error}", file=sys.stderr)
            return 2

        if not files_to_lint:
            reason = (
                "All LookML files were excluded by configuration."
                if found
                else "No LookML files found."
            )
            print(f"LookMate checked 0 files. {reason}")
            return 0

        linter = Linter(config=config)
        total_violations = 0
        total_skipped_checks = 0
        files_scanned = len(files_to_lint)

        grouped_violations = {}
        for file in files_to_lint:
            try:
                source = file.read_text(encoding="utf-8")
            except (OSError, UnicodeError) as error:
                print(f"Cannot read {file}: {error}", file=sys.stderr)
                return 2
            violations = linter.lint_string(source, filename=str(file))
            if violations:
                grouped_violations[str(file)] = violations
                total_violations += sum(
                    violation.severity != "warning" for violation in violations
                )
                total_skipped_checks += sum(
                    violation.severity == "warning" for violation in violations
                )

        for filename, violations in grouped_violations.items():
            print(f"\n{BOLD}{CYAN}{filename}{RESET}")
            for violation in violations:
                line = str(violation.line) if violation.line is not None else "unknown"
                line_str = f"{YELLOW}{line:<7}{RESET}"
                code_str = f"{MAGENTA}[{violation.rule_code}]{RESET}"
                print(f"  {line_str} {code_str:<7} {violation.message}")

        if total_violations > 0:
            skipped_summary = (
                f" {total_skipped_checks} checks were skipped."
                if total_skipped_checks
                else ""
            )
            print(
                f"\n{RED}{BOLD}❌ Found {total_violations} violations across {files_scanned} files.{skipped_summary}{RESET}",
                file=sys.stderr,
            )
            return 1

        if total_skipped_checks:
            print(
                f"\n{YELLOW}LookMate checked {files_scanned} files; "
                f"{total_skipped_checks} checks were skipped because model context was incomplete.{RESET}"
            )
            return 0

        print(
            f"\n{GREEN}✅ LookMate checked {files_scanned} files. All good, mate!{RESET}"
        )
        return 0

    return 2


if __name__ == "__main__":
    sys.exit(main())
