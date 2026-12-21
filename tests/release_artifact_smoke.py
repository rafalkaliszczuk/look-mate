"""Check documented CLI examples and JSON contracts from an installed artifact."""

import importlib.metadata
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import look_mate


def run(cli: Path, cwd: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [str(cli), *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        check=False,
        timeout=10,
    )


def read_json(result: subprocess.CompletedProcess[str]) -> dict:
    assert not result.stderr, result.stderr
    report = json.loads(result.stdout)
    assert report["schema_version"] == 1
    assert set(report) == {
        "schema_version",
        "status",
        "counts",
        "findings",
        "skipped_checks",
        "errors",
        "notices",
    }
    return report


def main() -> None:
    cli = Path(sys.argv[1]).resolve()
    expected_version = sys.argv[2]
    repo_root = Path(sys.argv[3]).resolve()

    actual_version = importlib.metadata.version("look-mate")
    assert actual_version == expected_version, (actual_version, expected_version)
    package_path = Path(look_mate.__file__).resolve()
    assert package_path.is_relative_to(Path(sys.prefix).resolve()), (
        f"Expected installed package under {sys.prefix}, got {package_path}"
    )

    with tempfile.TemporaryDirectory(prefix="look-mate-release-smoke-") as temp_dir:
        cwd = Path(temp_dir)
        clean_path = cwd / "clean.view.lkml"
        bad_path = cwd / "bad.view.lkml"
        clean_path.write_text(
            (repo_root / "examples/clean.view.lkml").read_text(encoding="utf-8"),
            encoding="utf-8",
        )
        bad_path.write_text(
            (repo_root / "examples/bad.view.lkml").read_text(encoding="utf-8"),
            encoding="utf-8",
        )

        clean = run(cli, cwd, "lint", "--format", "json", clean_path.name)
        assert clean.returncode == 0
        clean_report = read_json(clean)
        assert clean_report["status"] == "passed"
        assert clean_report["findings"] == []

        bad = run(cli, cwd, "lint", "--format", "json", bad_path.name)
        assert bad.returncode == 1
        bad_report = read_json(bad)
        assert bad_report["status"] == "findings"
        assert bad_report["findings"]

        broken_path = cwd / "broken.view.lkml"
        broken_path.write_text("view: okay {}\n\nview: broken {", encoding="utf-8")
        parser_error = run(cli, cwd, "lint", "--format", "json", broken_path.name)
        assert parser_error.returncode == 2
        parser_report = read_json(parser_error)
        assert parser_report["status"] == "error"
        assert parser_report["errors"]
        assert parser_report["errors"][0]["rule"] == "L000"

        explain = run(cli, cwd, "explain", "M001")
        assert explain.returncode == 0, explain.stderr
        assert "M001" in explain.stdout

        (cwd / "lookmate.toml").write_text(
            "[rules.X999]\nenabled = false\n", encoding="utf-8"
        )
        invalid_config = run(cli, cwd, "lint", "--format", "json", clean_path.name)
        assert invalid_config.returncode == 2
        error_report = read_json(invalid_config)
        assert error_report["status"] == "error"
        assert error_report["errors"]

    print(
        f"Installed look-mate {actual_version} smoke checks passed on "
        f"Python {sys.version_info.major}.{sys.version_info.minor} ({package_path})"
    )


if __name__ == "__main__":
    main()
