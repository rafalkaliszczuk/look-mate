import argparse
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


def collect_files(
    paths: list[str], exclude_patterns: list[str], root_path: Path
) -> list[Path]:
    collected_files = []

    for path_str in paths:
        path = Path(path_str)

        if path.is_dir():
            candidates: list[Path] = list(path.rglob("*.lkml"))

        elif path.is_file() and path.suffix == ".lkml":
            candidates = [path]

        else:
            continue

        for candidate in candidates:
            if not is_excluded(candidate, exclude_patterns, root_path):
                collected_files.append(candidate)

    return sorted(list(set(collected_files)))


def main() -> int:
    parser = argparse.ArgumentParser(description="LookMate Linter")
    subparsers = parser.add_subparsers(dest="command", help="Commands")

    # Lint command
    lint_parser = subparsers.add_parser("lint", help="Lint LookML files")
    lint_parser.add_argument("files", nargs="*", help="Files or directories to lint")

    # Explain command
    explain_parser = subparsers.add_parser("explain", help="Explain a specific rule")
    explain_parser.add_argument("rule_code", help="Rule code to explain (e.g. D001)")

    args = parser.parse_args()

    # Default to lint if no command provided but files are present
    if not args.command and getattr(args, "files", None):
        args.command = "lint"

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

    elif args.command == "lint":
        if not args.files:
            print("No files provided to lint.")
            return 0

        config = resolve_config()

        root_path = config.project_root
        files_to_lint = collect_files(args.files, config.exclude, root_path)

        if not files_to_lint:
            print("No files to lint.")
            return 0

        linter = Linter(config=config)
        total_violations = 0
        files_scanned = len(files_to_lint)

        grouped_violations = {}
        for file in files_to_lint:
            violations = linter.lint_path(file)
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

        # Catchy sukces!
        print(
            f"\n{GREEN}✅ LookMate checked {files_scanned} files. All good, mate!{RESET}"
        )
        return 0

    parser.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
