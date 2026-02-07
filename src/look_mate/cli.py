import argparse
import sys


def main() -> int:
    parser = argparse.ArgumentParser(description="LookMate Linter")
    parser.add_argument("files", nargs="*", help="Files to lint")

    args = parser.parse_args()  # noqa: F841

    # Na razie nic nie robimy z plikami, po prostu zwracamy sukces
    return 0


if __name__ == "__main__":
    sys.exit(main())
