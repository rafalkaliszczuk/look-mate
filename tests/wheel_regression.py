"""Exercise the installed wheel's edit, diagnose, fix, and rerun path."""

import json
import subprocess
import sys
import tempfile
from pathlib import Path

import look_mate


def run_lint(cli: Path, source_path: Path, cwd: Path) -> tuple[int, dict]:
    result = subprocess.run(
        [str(cli), "lint", "--format", "json", str(source_path)],
        cwd=cwd,
        capture_output=True,
        text=True,
        check=False,
        timeout=10,
    )
    if result.stderr:
        raise AssertionError(f"JSON lint wrote to stderr: {result.stderr}")
    return result.returncode, json.loads(result.stdout)


def locations(report: dict) -> list[tuple[str | None, str | None, int | None]]:
    return [(item["rule"], item["path"], item["line"]) for item in report["findings"]]


def main() -> None:
    cli, before_path, edited_path = (Path(arg).resolve() for arg in sys.argv[1:])
    package_path = Path(look_mate.__file__).resolve()
    assert package_path.is_relative_to(Path(sys.prefix).resolve()), (
        f"Expected installed wheel package under {sys.prefix}, got {package_path}"
    )
    before_source = before_path.read_text(encoding="utf-8")
    edited_source = edited_path.read_text(encoding="utf-8")

    with tempfile.TemporaryDirectory(prefix="look-mate-regression-") as temp_dir:
        cwd = Path(temp_dir)
        source_path = cwd / "users.view.lkml"

        source_path.write_text(before_source, encoding="utf-8")
        status, report = run_lint(cli, source_path, cwd)
        assert status == 1
        assert locations(report) == [("M003", "users.view.lkml", 8)]

        source_path.write_text(edited_source, encoding="utf-8")
        status, report = run_lint(cli, source_path, cwd)
        assert status == 1
        assert locations(report) == [
            ("V003", "users.view.lkml", 8),
            ("M003", "users.view.lkml", 13),
        ]

        explanation = subprocess.run(
            [str(cli), "explain", "V003"],
            cwd=cwd,
            capture_output=True,
            text=True,
            check=False,
            timeout=10,
        )
        assert explanation.returncode == 0

        source_path.write_text(before_source, encoding="utf-8")
        status, report = run_lint(cli, source_path, cwd)
        assert status == 1
        assert locations(report) == [("M003", "users.view.lkml", 8)]

    print(f"Installed wheel regression passed with {package_path}")


if __name__ == "__main__":
    main()
