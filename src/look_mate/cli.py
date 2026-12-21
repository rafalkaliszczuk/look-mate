import argparse
import fnmatch
import os
import stat
import sys
from pathlib import Path

from look_mate.linter import Linter
from look_mate.config import resolve_config
from look_mate.registry import get_rule_by_code

# ANSI escape codes for colors and formatting
GREEN = "\033[92m"
RED = "\033[91m"
BOLD = "\033[1m"
RESET = "\033[0m"
CYAN = "\033[96m"
YELLOW = "\033[93m"
MAGENTA = "\033[95m"


def is_excluded(file_path: Path, patterns: list[str], root_path: Path) -> bool:
    try:
        rel_path = file_path.relative_to(root_path)
    except ValueError:
        rel_path = file_path

    for pattern in patterns:
        if rel_path.match(pattern):
            return True

    return False


def collect_files(paths: list[str]) -> dict[Path, Path]:
    """Map resolved paths to a stable input spelling for diagnostics."""

    def raise_error(error: OSError) -> None:
        raise error

    candidates: set[Path] = set()
    for name in paths:
        if stat.S_ISDIR(os.stat(name).st_mode):
            for directory, _, filenames in os.walk(name, onerror=raise_error):
                candidates.update(
                    Path(directory) / filename
                    for filename in fnmatch.filter(filenames, "*.lkml")
                )
        else:
            path = Path(name)
            if not path.match("*.lkml"):
                raise ValueError(f"Expected a .lkml file or directory: {name}")
            # Explicit paths must be accessible even if excluded from linting.
            if not os.access(path, os.R_OK):
                raise ValueError(f"Cannot read file: {name}")
            candidates.add(path)

    files: dict[Path, Path] = {}
    for path in sorted(candidates):
        if not stat.S_ISREG(path.stat().st_mode):
            raise ValueError(f"Expected a regular file: {path}")
        files.setdefault(path.resolve(), path)
    return files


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
        if rule_cls.config_options:
            print(f"\n{BOLD}{YELLOW}Config options:{RESET}\n")
            for option, description in rule_cls.config_options.items():
                print(f"  {option}: {description}")
        return 0

    if args.command == "lint":
        config = resolve_config()
        try:
            candidates = collect_files(args.files)
        except OSError as error:
            print(f"Cannot access {error.filename}: {error.strerror}", file=sys.stderr)
            return 2
        except ValueError as error:
            print(f"Invalid input: {error}", file=sys.stderr)
            return 2

        files_to_lint = [
            path
            for resolved, path in candidates.items()
            if not is_excluded(resolved, config.exclude, config.project_root)
        ]

        if not files_to_lint:
            reason = (
                "All LookML files were excluded by configuration."
                if candidates
                else "No LookML files found."
            )
            print(f"LookMate checked 0 files. {reason}")
            return 0

        linter = Linter(config=config)
        total_violations = 0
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
                total_violations += len(violations)

        for filename, violations in grouped_violations.items():
            print(f"\n{BOLD}{CYAN}{filename}{RESET}")
            for violation in violations:
                line_str = f"{YELLOW}{violation.line:<4}{RESET}"
                code_str = f"{MAGENTA}[{violation.rule_code}]{RESET}"
                print(f"  {line_str} {code_str:<7} {violation.message}")

        if total_violations > 0:
            print(
                f"\n{RED}{BOLD}❌ Found {total_violations} violations across {files_scanned} files.{RESET}",
                file=sys.stderr,
            )
            return 1

        print(
            f"\n{GREEN}✅ LookMate checked {files_scanned} files. All good, mate!{RESET}"
        )
        return 0

    return 2


if __name__ == "__main__":
    sys.exit(main())
