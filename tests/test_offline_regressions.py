import json
import subprocess
import sys
from pathlib import Path

import pytest

from look_mate.config import LookMateConfig, RuleConfig
from look_mate.linter import Linter
from look_mate.registry import get_all_rules


ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests" / "fixtures" / "issue31"
BEFORE = FIXTURES / "users_before.view.lkml"
SECOND_PRIMARY_KEY = FIXTURES / "users_second_primary_key.view.lkml"

BUILTIN_RULE_CASES = [
    (
        "D001",
        "view: users {\n  dimension: user_pk { primary_key: yes }\n}\n",
        "view: users {\n  dimension: user_id { primary_key: yes }\n}\n",
        2,
    ),
    (
        "D002",
        'view: users {\n  dimension: status { description: "Status" }\n}\n',
        "view: users {\n  dimension: status { type: string }\n}\n",
        2,
    ),
    (
        "M001",
        "view: users {\n  measure: user_count { type: count }\n}\n",
        "view: users {\n  measure: user_count { sql: ${TABLE}.id ;; }\n}\n",
        2,
    ),
    (
        "M002",
        'view: users {\n  measure: user_count { type: count description: "Users" }\n}\n',
        "view: users {\n  measure: user_count { type: count }\n}\n",
        2,
    ),
    (
        "M003",
        "view: users {\n  measure: user_count { type: sum value_format_name: decimal_0 }\n}\n",
        "view: users {\n  measure: user_count { type: sum }\n}\n",
        2,
    ),
    (
        "N001",
        "view: users {\n  dimension: user_id { type: string }\n}\n",
        "view: users {\n  dimension: UserId { type: string }\n}\n",
        2,
    ),
    (
        "V001",
        'view: users {\n  label: "Users"\n}\n',
        "view: users {}\n",
        1,
    ),
    (
        "V002",
        'view: users {\n  label: "Users"\n}\n',
        'view: users {\n  label: "Users"\n}\nview: orders {\n  label: "Orders"\n}\n',
        4,
    ),
    (
        "V003",
        "view: users {\n  dimension: user_pk { primary_key: yes }\n}\n",
        "view: users {\n  dimension: user_pk { primary_key: yes }\n  dimension: account_pk { primary_key: yes }\n}\n",
        3,
    ),
]


@pytest.mark.parametrize(
    ("rule_code", "clean_source", "failing_source", "failing_line"),
    BUILTIN_RULE_CASES,
    ids=[case[0] for case in BUILTIN_RULE_CASES],
)
def test_each_builtin_rule_has_clean_and_failing_offline_examples(
    rule_code, clean_source, failing_source, failing_line
):
    assert {rule.code for rule in get_all_rules()} == {
        "D001",
        "D002",
        "M001",
        "M002",
        "M003",
        "N001",
        "V001",
        "V002",
        "V003",
    }
    linter = Linter(config=LookMateConfig(rules={rule_code: RuleConfig()}))

    assert linter.lint_string(clean_source, "clean.view.lkml") == []
    violations = linter.lint_string(failing_source, "failing.view.lkml")
    assert [
        (item.rule_code, item.filename, item.line, item.severity) for item in violations
    ] == [(rule_code, "failing.view.lkml", failing_line, "error")]


@pytest.mark.parametrize(
    ("rule_code", "source", "visible_line"),
    [
        (
            "D002",
            "view: users {\n"
            "  fields_hidden_by_default: yes\n"
            "  dimension: implicit_hidden { type: string }\n"
            "  dimension: explicit_hidden { type: string hidden: yes }\n"
            "  dimension: explicit_visible { type: string hidden: no }\n"
            "}\n",
            5,
        ),
        (
            "M002",
            "view: users {\n"
            "  fields_hidden_by_default: yes\n"
            "  measure: implicit_hidden { type: count }\n"
            "  measure: explicit_hidden { type: count hidden: yes }\n"
            "  measure: explicit_visible { type: count hidden: no }\n"
            "}\n",
            5,
        ),
        (
            "M003",
            "view: users {\n"
            "  fields_hidden_by_default: yes\n"
            "  measure: implicit_hidden { type: sum }\n"
            "  measure: explicit_hidden { type: sum hidden: yes }\n"
            "  measure: explicit_visible { type: sum hidden: no }\n"
            "}\n",
            5,
        ),
    ],
    ids=["D002", "M002", "M003"],
)
def test_hidden_fields_and_explicit_visibility_override(
    rule_code, source, visible_line
):
    config = LookMateConfig(rules={rule_code: RuleConfig(ignore_hidden=True)})
    violations = Linter(config=config).lint_string(source, "visibility.view.lkml")

    assert [(item.rule_code, item.line, item.severity) for item in violations] == [
        (rule_code, visible_line, "error")
    ]


def test_incomplete_refinement_context_is_reported_as_skipped_checks():
    source = """view: +orders {
  measure: order_count {
    label: "Order Count"
  }
}
"""

    violations = Linter().lint_string(source, "orders.view.lkml")

    assert {(item.rule_code, item.line, item.severity) for item in violations} == {
        ("M001", 1, "warning"),
        ("M002", 1, "warning"),
        ("M003", 1, "warning"),
        ("V001", 1, "warning"),
        ("V003", 1, "warning"),
    }


def _run_json_lint(path: Path, cwd: Path) -> tuple[int, dict]:
    result = subprocess.run(
        [sys.executable, "-m", "look_mate.cli", "lint", "--format", "json", str(path)],
        cwd=cwd,
        capture_output=True,
        text=True,
        check=False,
        timeout=10,
    )
    assert result.stderr == ""
    return result.returncode, json.loads(result.stdout)


def _finding_locations(report: dict) -> list[tuple[str, str, int | None]]:
    return [(item["rule"], item["path"], item["line"]) for item in report["findings"]]


def test_primary_key_edit_explain_revert_and_rerun_preserve_other_findings(tmp_path):
    edited_file = tmp_path / "users.view.lkml"
    original_source = BEFORE.read_text(encoding="utf-8")
    edited_source = SECOND_PRIMARY_KEY.read_text(encoding="utf-8")

    edited_file.write_text(original_source, encoding="utf-8")
    baseline_status, baseline = _run_json_lint(edited_file, tmp_path)
    assert baseline_status == 1
    assert baseline["status"] == "findings"
    assert _finding_locations(baseline) == [("M003", "users.view.lkml", 8)]

    edited_file.write_text(edited_source, encoding="utf-8")
    failed_status, failed = _run_json_lint(edited_file, tmp_path)
    assert failed_status == 1
    assert failed["status"] == "findings"
    assert _finding_locations(failed) == [
        ("V003", "users.view.lkml", 8),
        ("M003", "users.view.lkml", 13),
    ]
    # The added block occupies lines 3–7; V003 points to the original declaration.
    v003 = next(item for item in failed["findings"] if item["rule"] == "V003")
    assert v003["line"] not in range(3, 8)

    explanation = subprocess.run(
        [sys.executable, "-m", "look_mate.cli", "explain", "V003"],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=False,
        timeout=10,
    )
    assert explanation.returncode == 0

    edited_file.write_text(original_source, encoding="utf-8")
    rerun_status, rerun = _run_json_lint(edited_file, tmp_path)
    assert rerun_status == 1
    assert rerun["status"] == "findings"
    assert _finding_locations(rerun) == [("M003", "users.view.lkml", 8)]
