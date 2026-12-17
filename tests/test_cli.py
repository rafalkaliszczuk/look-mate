"""CLI exit codes required by the approved lint contract."""

import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def run_cli(*args, cwd=ROOT):
    return subprocess.run(
        [sys.executable, "-m", "look_mate.cli", *map(str, args)],
        cwd=cwd,
        capture_output=True,
        text=True,
    )


def test_lint_reports_clean_and_violating_examples():
    clean = run_cli("lint", "examples/clean.view.lkml")
    assert clean.returncode == 0
    assert "checked 1 files" in clean.stdout
    bad = run_cli("lint", "examples/bad.view.lkml")
    assert bad.returncode == 1
    assert "examples/bad.view.lkml" in bad.stdout
    assert "M001" in bad.stdout


@pytest.mark.parametrize(
    "valid", ["examples/clean.view.lkml", "examples/bad.view.lkml"]
)
@pytest.mark.parametrize("missing_first", [True, False])
def test_missing_path_takes_precedence(valid, missing_first):
    paths = ["examples/missing.view.lkml", valid]
    result = run_cli("lint", *(paths if missing_first else reversed(paths)))
    assert result.returncode == 2
    assert "examples/missing.view.lkml" in result.stderr
    assert "checked" not in result.stdout
    assert "M001" not in result.stdout


def test_missing_arguments_help_and_explain():
    for args in [(), ("lint",)]:
        result = run_cli(*args)
        assert result.returncode == 2
        assert "usage:" in result.stderr
    for args in [("--help",), ("lint", "--help")]:
        result = run_cli(*args)
        assert result.returncode == 0
        assert "usage:" in result.stdout
    result = run_cli("explain", "M001")
    assert result.returncode == 0
    assert "M001" in result.stdout
    assert "Measure should have type specified" in result.stdout


def test_empty_directory_and_wrong_file_type(tmp_path):
    assert run_cli("lint", tmp_path).returncode == 2
    result = run_cli("lint", ROOT / "README.md")
    assert result.returncode == 2
    assert "README.md" in result.stderr


def test_excluded_files_are_not_empty_discovery(tmp_path):
    (tmp_path / "lookmate.toml").write_text('exclude = ["*.lkml"]\n')
    file = tmp_path / "bad.view.lkml"
    file.write_text((ROOT / "examples/bad.view.lkml").read_text())
    result = run_cli("lint", file, cwd=tmp_path)
    assert result.returncode == 0
    assert "excluded" in result.stdout
    missing = run_cli("lint", tmp_path / "missing.lkml", cwd=tmp_path)
    assert missing.returncode == 2
    assert "missing.lkml" in missing.stderr


def test_path_metadata_error_names_input():
    path = "x" * 1024 + ".lkml"
    result = run_cli("lint", path)
    assert result.returncode == 2
    assert path in result.stderr


def test_duplicate_paths_scan_once():
    relative = Path("examples/clean.view.lkml")
    result = run_cli("lint", relative, ROOT / relative)
    assert result.returncode == 0
    assert "checked 1 files" in result.stdout


def test_unreadable_content_is_an_input_error(tmp_path):
    file = tmp_path / "bad.view.lkml"
    file.write_bytes(b"\xff")
    result = run_cli("lint", file)
    assert result.returncode == 2
    assert str(file) in result.stderr
