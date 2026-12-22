import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
CLEAN = Path("examples/clean.view.lkml")
BAD = Path("examples/bad.view.lkml")


def run_cli(*args, cwd=ROOT, env=None):
    return subprocess.run(
        [sys.executable, "-m", "look_mate.cli", *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        env=env,
        timeout=10,
    )


def assert_input_error(result, path):
    assert result.returncode == 2
    assert str(path) in result.stderr
    assert "Traceback" not in result.stderr
    assert "All good" not in result.stdout
    assert "checked" not in result.stdout


def assert_configuration_error(result, path, option):
    assert result.returncode == 2
    assert str(path) in result.stderr
    assert option in result.stderr
    assert "Traceback" not in result.stderr
    assert "checked" not in result.stdout


@pytest.mark.parametrize("args", [(), ("lint",)])
def test_missing_arguments_are_usage_errors(args):
    result = run_cli(*args)
    assert result.returncode == 2
    assert "usage:" in result.stderr


@pytest.mark.parametrize("args", [("--help",), ("lint", "--help"), ("explain", "M001")])
def test_help_and_explain_still_succeed(args):
    result = run_cli(*args)
    assert result.returncode == 0
    assert ("M001" if "explain" in args else "usage:") in result.stdout


@pytest.mark.parametrize("rule_code", ["D002", "M002", "M003"])
def test_explain_shows_builtin_activation_and_hidden_field_defaults(rule_code):
    result = run_cli("explain", rule_code)

    assert result.returncode == 0
    assert "enabled: true (built-in default)" in result.stdout
    assert "ignore_hidden: true (built-in default)" in result.stdout


def test_explain_m003_documents_supported_types_and_examples():
    result = run_cli("explain", "M003")
    assert result.returncode == 0
    assert "count, sum, average, or number" in result.stdout
    assert "non-whitespace value" in result.stdout
    assert "type: sum" in result.stdout
    assert 'value_format: "   "' in result.stdout


@pytest.mark.parametrize(
    "configuration, option",
    [
        ("[rules.X999]\nenabled = false\n", "X999"),
        ("[rules.D001]\nenabeld = false\n", "enabeld"),
        ('[rules.D001]\nenabled = "false"\n', "enabled"),
        ("[rules.D002]\nignore_hidden = 1\n", "ignore_hidden"),
        ('exclude = "views/**"\n', "exclude"),
        ("[rules.D001\nenabled = false\n", "TOML"),
        ('[rules.D001]\npattern = "["\n', "pattern"),
        ('exlude = ["views/**"]\n', "exlude"),
    ],
)
def test_invalid_configuration_fails_before_linting(tmp_path, configuration, option):
    config = tmp_path / "lookmate.toml"
    config.write_text(configuration)
    empty_view = tmp_path / "empty.view.lkml"
    empty_view.write_text("view: empty {}\n")

    result = run_cli("lint", empty_view, cwd=tmp_path)

    assert_configuration_error(result, config, option)


@pytest.mark.parametrize("other", [(), (CLEAN,), (BAD,)])
def test_missing_input_takes_precedence(tmp_path, other):
    missing = tmp_path / "missing.view.lkml"
    result = run_cli("lint", *other, missing)
    assert_input_error(result, missing)
    assert "M001" not in result.stdout


@pytest.mark.parametrize(
    "path", ["README.md", "x" * 1024 + ".lkml", r"missing\file.lkml"]
)
def test_invalid_input_names_the_path(path):
    assert_input_error(run_cli("lint", path), path)


def test_unreadable_content_in_mixed_input(tmp_path):
    broken = tmp_path / "broken.lkml"
    broken.write_bytes(b"\xff")
    assert_input_error(run_cli("lint", broken, CLEAN), broken)


@pytest.mark.parametrize("directory", [False, True])
def test_permission_denied_in_mixed_input(tmp_path, directory):
    denied = tmp_path / "private.lkml"
    if directory:
        denied.mkdir()
    else:
        denied.touch()
    denied.chmod(0)
    try:
        if os.access(denied, os.R_OK):
            pytest.skip("This user can still read the restricted path")
        assert_input_error(run_cli("lint", CLEAN, denied), denied)
        if not directory:
            (tmp_path / "lookmate.toml").write_text('exclude = ["*.lkml"]\n')
            assert_input_error(run_cli("lint", denied, cwd=tmp_path), denied)
    finally:
        denied.chmod(0o700)


def test_empty_directory_reports_zero_files(tmp_path):
    result = run_cli("lint", tmp_path)
    assert result.returncode == 0
    assert "checked 0 files" in result.stdout
    assert "No LookML files found" in result.stdout
    assert "All good" not in result.stdout


def test_exclusions_use_project_root_from_subdirectory(tmp_path):
    (tmp_path / "lookmate.toml").write_text('exclude = ["views/*.lkml"]\n')
    views = tmp_path / "views"
    views.mkdir()
    excluded = views / "excluded.lkml"
    excluded.write_text((ROOT / BAD).read_text())

    for path in (excluded.name, excluded, ".", ".."):
        result = run_cli("lint", path, cwd=views)
        assert result.returncode == 0
        assert "checked 0 files" in result.stdout
        assert "excluded" in result.stdout
        assert "All good" not in result.stdout

    missing = "missing.lkml"
    assert_input_error(run_cli("lint", missing, cwd=views), missing)


def test_relative_and_absolute_inputs_count_once():
    result = run_cli("lint", CLEAN, ROOT / CLEAN)
    assert result.returncode == 0
    assert "checked 1 files" in result.stdout


def test_case_variants_follow_the_filesystem(tmp_path):
    original = tmp_path / "views" / "orders.lkml"
    variant = tmp_path / "VIEWS" / "orders.lkml"
    original.parent.mkdir()
    original.write_text((ROOT / BAD).read_text())
    if not variant.exists():
        variant.parent.mkdir()
        variant.write_text((ROOT / BAD).read_text())
    same_file = original.samefile(variant)

    result = run_cli("lint", "views/orders.lkml", variant, cwd=tmp_path)
    assert result.returncode == 1
    assert result.stdout.count("[M001]") == (1 if same_file else 2)

    (tmp_path / "lookmate.toml").write_text('exclude = ["views/*.lkml"]\n')
    result = run_cli("lint", variant, cwd=tmp_path)
    assert result.returncode == (0 if same_file else 1)
    assert ("excluded" if same_file else "[M001]") in result.stdout


def test_overlapping_directories_report_each_violation_once(tmp_path):
    views = tmp_path / "views"
    views.mkdir()
    (views / BAD.name).write_text((ROOT / BAD).read_text())
    (tmp_path / CLEAN.name).write_text((ROOT / CLEAN).read_text())
    result = run_cli("lint", ".", views, "views/../views", cwd=tmp_path)
    assert result.returncode == 1
    assert result.stdout.count("[M001]") == 1
    assert "across 2 files" in result.stderr


def test_parse_error_reports_parser_line_and_fails_scan(tmp_path):
    invalid = tmp_path / "broken.view.lkml"
    invalid.write_text(
        "view: okay {\n  dimension: fine { type: string }\n}\n\nview: broken {"
    )

    result = run_cli("lint", invalid)

    assert result.returncode == 2
    assert "5      " in result.stdout
    assert "line 5" in result.stdout
    assert "All good" not in result.stdout


def test_partial_model_context_lists_skipped_checks_without_clean_claim(tmp_path):
    refinement = tmp_path / "orders.view.lkml"
    refinement.write_text(
        'view: +orders {\n  measure: order_count {\n    label: "Order Count"\n  }\n}\n'
    )

    result = run_cli("lint", refinement)

    assert result.returncode == 0
    assert "Skipped M001" in result.stdout
    assert "Skipped M002" in result.stdout
    assert "Skipped M003" in result.stdout
    assert "dependency resolution" in result.stdout
    assert "checks were skipped" in result.stdout
    assert "All good" not in result.stdout


def read_json_result(result):
    assert result.stderr == ""
    return json.loads(result.stdout)


def test_json_clean_and_findings_exit_codes():
    clean = run_cli("lint", "--format", "json", CLEAN)
    assert clean.returncode == 0
    clean_report = read_json_result(clean)
    assert clean_report["schema_version"] == 1
    assert clean_report["status"] == "passed"
    assert clean_report["counts"] == {
        "files_scanned": 1,
        "findings": 0,
        "skipped_checks": 0,
        "errors": 0,
    }
    assert clean_report["findings"] == []

    findings = run_cli("lint", "--format", "json", BAD)
    assert findings.returncode == 1
    finding_report = read_json_result(findings)
    assert finding_report["status"] == "findings"
    assert finding_report["counts"]["findings"] > 0
    finding = finding_report["findings"][0]
    assert finding["rule"]
    assert finding["path"] == "examples/bad.view.lkml"
    assert finding["line"] is not None
    assert finding["message"]


def test_json_v1_keeps_each_additional_v003_diagnostic(tmp_path):
    source = tmp_path / "users.view.lkml"
    source.write_text(
        """view: users {
  dimension: user_pk { primary_key: yes }
  dimension: account_pk { primary_key: yes }
  dimension: tenant_pk { primary_key: yes }
}
"""
    )

    result = run_cli("lint", "--format", "json", source, cwd=tmp_path)

    assert result.returncode == 1
    report = read_json_result(result)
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
    v003 = [item for item in report["findings"] if item["rule"] == "V003"]
    assert [(item["path"], item["line"]) for item in v003] == [
        ("users.view.lkml", 3),
        ("users.view.lkml", 4),
    ]
    assert all(
        set(item) == {"rule", "path", "line", "line_end", "message"} for item in v003
    )


def test_json_reports_skipped_checks_and_parser_failure(tmp_path):
    refinement = tmp_path / "views" / "orders.lkml"
    refinement.parent.mkdir()
    refinement.write_text(
        'view: +orders { measure: order_count { label: "Order Count" } }\n'
    )

    skipped = run_cli("lint", "--format", "json", refinement, cwd=tmp_path)
    assert skipped.returncode == 0
    skipped_report = read_json_result(skipped)
    assert skipped_report["counts"]["skipped_checks"] > 0
    assert skipped_report["skipped_checks"]
    assert skipped_report["skipped_checks"][0]["rule"]
    assert skipped_report["skipped_checks"][0]["path"] == "views/orders.lkml"
    assert skipped_report["skipped_checks"][0]["message"].startswith("Skipped ")

    broken = tmp_path / "views" / "broken.lkml"
    broken.write_text("view: okay {}\n\nview: broken {")
    failed = run_cli("lint", "--format", "json", broken, cwd=tmp_path)
    assert failed.returncode == 2
    failed_report = read_json_result(failed)
    assert failed_report["status"] == "error"
    assert failed_report["counts"]["errors"] == 1
    assert failed_report["errors"][0]["rule"] == "L000"
    assert failed_report["errors"][0]["path"] == "views/broken.lkml"
    assert failed_report["errors"][0]["line"] == 3


def test_json_reports_configuration_and_missing_input_errors(tmp_path):
    config = tmp_path / "lookmate.toml"
    config.write_text('[rules.D001]\npattern = "["\n')
    invalid_config = run_cli("lint", "--format", "json", "missing.lkml", cwd=tmp_path)
    assert invalid_config.returncode == 2
    config_report = read_json_result(invalid_config)
    assert config_report["counts"]["errors"] == 1
    assert config_report["errors"][0]["path"] == "lookmate.toml"
    assert "pattern" in config_report["errors"][0]["message"]
    assert str(tmp_path) not in invalid_config.stdout

    config.unlink()
    missing = tmp_path / "missing.lkml"
    mixed = run_cli("lint", "--format", "json", ROOT / BAD, missing, cwd=tmp_path)
    assert mixed.returncode == 2
    mixed_report = read_json_result(mixed)
    assert mixed_report["status"] == "error"
    assert mixed_report["counts"]["errors"] == 1
    assert mixed_report["counts"]["findings"] > 0
    assert mixed_report["errors"][0]["path"] == "missing.lkml"


def test_json_mixed_parser_error_takes_precedence_over_findings(tmp_path):
    broken = tmp_path / "broken.lkml"
    broken.write_text("view: broken {")

    result = run_cli("lint", "--format", "json", ROOT / BAD, broken, cwd=tmp_path)

    assert result.returncode == 2
    report = read_json_result(result)
    assert report["status"] == "error"
    assert report["counts"]["errors"] == 1
    assert report["counts"]["findings"] > 0
    assert report["errors"][0]["path"] == "broken.lkml"


def test_json_is_stable_across_input_order_and_hash_seeds(tmp_path):
    paths = []
    for name in ("a.lkml", "b.lkml"):
        path = tmp_path / "views" / name
        path.parent.mkdir(exist_ok=True)
        path.write_text((ROOT / BAD).read_text())
        paths.append(path)

    reports = []
    runs = (
        ("1", paths),
        ("42", paths),
        ("1", list(reversed(paths))),
        ("42", list(reversed(paths))),
    )
    for seed, ordered in runs:
        env = os.environ.copy()
        env["PYTHONHASHSEED"] = seed
        result = run_cli(
            "lint",
            "--format",
            "json",
            *(str(path) for path in ordered),
            cwd=tmp_path,
            env=env,
        )
        assert result.returncode == 1
        reports.append(read_json_result(result))

    assert all(report == reports[0] for report in reports[1:])
    diagnostics = reports[0]["findings"]
    assert diagnostics == sorted(
        diagnostics,
        key=lambda item: (
            item["path"],
            item["line"] is None,
            item["line"] or 0,
            item["rule"],
            item["message"],
            item["line_end"] or 0,
        ),
    )


def test_json_paths_are_relative_to_project_root_from_subdirectory(tmp_path):
    (tmp_path / "lookmate.toml").write_text("exclude = []\n")
    nested = tmp_path / "views" / "nested"
    nested.mkdir(parents=True)
    source = nested / "bad.lkml"
    source.write_text((ROOT / BAD).read_text())

    result = run_cli("lint", "--format", "json", "bad.lkml", cwd=nested)

    assert result.returncode == 1
    report = read_json_result(result)
    assert report["findings"][0]["path"] == "views/nested/bad.lkml"
