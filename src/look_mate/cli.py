import argparse
import sys
from pathlib import Path
from look_mate.linter import Linter
from look_mate.config import resolve_config

# ANSI escape codes for colors and formatting
GREEN = "\033[92m"
RED = "\033[91m"
BOLD = "\033[1m"
RESET = "\033[0m"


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
    parser.add_argument("files", nargs="*", help="Files to lint")
    args = parser.parse_args()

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

    for file in files_to_lint:
        violations = linter.lint_path(file)
        if violations:
            total_violations += len(violations)
            for violation in violations:
                print(
                    f"{RED}{violation.filename}:{violation.line}{RESET} [{BOLD}{violation.rule_code}{RESET}] {violation.message}"
                )

    if total_violations > 0:
        print(
            f"\n{RED}{BOLD}❌ Found {total_violations} violations across {files_scanned} files.{RESET}",
            file=sys.stderr,
        )
        return 1

    # Catchy sukces!
    print(f"\n{GREEN}✅ LookMate checked {files_scanned} files. All good, mate!{RESET}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
