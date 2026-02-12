import argparse
import sys

from look_mate.linter import Linter
from look_mate.config import resolve_config

# ANSI escape codes for colors and formatting
GREEN = "\033[92m"
RED = "\033[91m"
BOLD = "\033[1m"
RESET = "\033[0m"


def main() -> int:
    parser = argparse.ArgumentParser(description="LookMate Linter")
    parser.add_argument("files", nargs="*", help="Files to lint")
    args = parser.parse_args()

    if not args.files:
        print("No files provided to lint.")
        return 0

    config = resolve_config()
    linter = Linter(config=config)
    total_violations = 0
    files_scanned = len(args.files)

    for file in args.files:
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
