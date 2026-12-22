import json
import os
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

from look_mate import __version__


def test_engine_version_matches_project_metadata():
    project = tomllib.loads(
        (Path(__file__).resolve().parents[1] / "pyproject.toml").read_text()
    )
    assert __version__ == project["project"]["version"]


def git(root: Path, *args: str) -> str:
    result = subprocess.run(
        ["git", *args], cwd=root, capture_output=True, text=True, check=True
    )
    return result.stdout.strip()


def init_repo(root: Path) -> None:
    root.mkdir(parents=True, exist_ok=True)
    git(root, "init", "-q")
    git(root, "config", "user.name", "Look Mate tests")
    git(root, "config", "user.email", "look-mate-tests@example.invalid")


def commit_all(root: Path, message: str) -> str:
    git(root, "add", "--all")
    git(root, "commit", "-qm", message)
    return git(root, "rev-parse", "HEAD")


def run_review(root: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "look_mate.cli", "review", *args],
        cwd=root,
        capture_output=True,
        text=True,
        check=False,
        timeout=10,
    )


def json_report(result: subprocess.CompletedProcess[str]) -> dict:
    assert result.stderr == ""
    return json.loads(result.stdout)


def test_review_clean_comparison_has_resolved_baseline_and_scope(tmp_path):
    init_repo(tmp_path)
    view = tmp_path / "users.view.lkml"
    view.write_text(
        'view: users { label: "Users" dimension: user_pk { primary_key: yes description: "User key" } }\n'
    )
    base = commit_all(tmp_path, "baseline")
    view.write_text(
        '# harmless comment\nview: users { label: "Users" dimension: user_pk { primary_key: yes description: "User key" } }\n'
    )

    result = run_review(tmp_path, "--format", "json")

    assert result.returncode == 0
    report = json_report(result)
    assert report["schema_version"] == 2
    assert report["engine"] == {"name": "look-mate", "version": __version__}
    assert report["status"] == "passed"
    assert report["baseline"]["commit"] == base
    assert report["candidate"]["label"] == "working tree"
    assert report["file_scope"][0]["baseline"]["path"] == "users.view.lkml"
    assert len(report["file_scope"][0]["candidate"]["sha256"]) == 64
    assert report["conflicts"] == []

    text_result = run_review(tmp_path)
    assert text_result.returncode == 0
    assert f"Baseline: HEAD ({base})" in text_result.stdout
    assert f"Engine: look-mate {__version__}" in text_result.stdout
    assert "Candidate: working tree" in text_result.stdout
    assert "[modified] users.view.lkml -> users.view.lkml" in text_result.stdout
    assert "V003 conflicts:\n  none" in text_result.stdout


def test_review_classifies_conflict_even_when_diagnostic_is_outside_edited_lines(
    tmp_path,
):
    init_repo(tmp_path)
    view = tmp_path / "users.view.lkml"
    view.write_text(
        'view: users {\n  label: "Users"\n'
        '  dimension: user_pk { primary_key: yes description: "User key" }\n}\n'
    )
    commit_all(tmp_path, "one primary key")
    view.write_text(
        'view: users {\n  label: "Users"\n'
        '  dimension: account_pk { primary_key: yes description: "Account key" }\n'
        '  dimension: user_pk { primary_key: yes description: "User key" }\n}\n'
    )

    result = run_review(tmp_path, "--format", "json")
    report = json_report(result)

    assert result.returncode == 1
    assert len(report["conflicts"]) == 1
    conflict = report["conflicts"][0]
    assert conflict["classification"] == "new"
    assert [member["name"] for member in conflict["candidate"]["members"]] == [
        "account_pk",
        "user_pk",
    ]
    assert [member["name"] for member in conflict["added_members"]] == [
        "account_pk",
        "user_pk",
    ]


def test_review_reports_third_key_as_worsened_existing_conflict(tmp_path):
    init_repo(tmp_path)
    view = tmp_path / "users.view.lkml"
    view.write_text(
        'view: users { label: "Users"\n'
        '  dimension: user_pk { primary_key: yes description: "User key" }\n'
        '  dimension: account_pk { primary_key: yes description: "Account key" }\n}\n'
    )
    commit_all(tmp_path, "existing conflict")
    view.write_text(
        'view: users { label: "Users"\n'
        '  dimension: user_pk { primary_key: yes description: "User key" }\n'
        '  dimension: account_pk { primary_key: yes description: "Account key" }\n'
        '  dimension: tenant_pk { primary_key: yes description: "Tenant key" }\n}\n'
    )

    result = run_review(tmp_path, "--format", "json")
    conflict = json_report(result)["conflicts"][0]

    assert result.returncode == 1
    assert conflict["classification"] == "existing"
    assert conflict["detail"] == "worsened"
    assert [member["name"] for member in conflict["candidate"]["members"]] == [
        "user_pk",
        "account_pk",
        "tenant_pk",
    ]
    assert [member["name"] for member in conflict["added_members"]] == ["tenant_pk"]


def test_review_repair_keeps_other_findings_visible_and_is_incomplete(tmp_path):
    init_repo(tmp_path)
    view = tmp_path / "users.view.lkml"
    view.write_text(
        'view: users { label: "Users"\n'
        '  dimension: user_pk { primary_key: yes description: "User key" }\n'
        '  dimension: account_pk { primary_key: yes description: "Account key" }\n'
        '  measure: user_total { type: sum description: "Total users" }\n}\n'
    )
    commit_all(tmp_path, "conflict and older measure finding")
    view.write_text(
        'view: users { label: "Users"\n'
        '  dimension: user_pk { primary_key: yes description: "User key" }\n'
        '  measure: user_total { type: sum description: "Total users" }\n}\n'
    )

    result = run_review(tmp_path, "--format", "json")
    report = json_report(result)

    assert result.returncode == 2
    assert report["status"] == "incomplete"
    assert report["conflicts"][0]["classification"] == "resolved"
    assert {item["rule"] for item in report["uncompared_findings"]} == {"M003"}
    assert {item["classification"] for item in report["uncompared_findings"]} == {
        "uncompared"
    }
    assert {item["side"] for item in report["uncompared_findings"]} == {
        "baseline",
        "working_tree",
    }
    assert any(
        item["code"] == "uncompared_finding" for item in report["incomplete_reasons"]
    )


def test_review_parser_error_and_new_conflict_keep_mixed_results(tmp_path):
    init_repo(tmp_path)
    (tmp_path / "users.view.lkml").write_text(
        'view: users { label: "Users" dimension: user_pk { primary_key: yes description: "User key" } }\n'
    )
    (tmp_path / "broken.view.lkml").write_text('view: broken { label: "Broken" }\n')
    commit_all(tmp_path, "baseline")
    (tmp_path / "users.view.lkml").write_text(
        'view: users { label: "Users"\n'
        '  dimension: user_pk { primary_key: yes description: "User key" }\n'
        '  dimension: account_pk { primary_key: yes description: "Account key" }\n}\n'
    )
    (tmp_path / "broken.view.lkml").write_text("view: broken {\n")

    result = run_review(tmp_path, "--format", "json")
    report = json_report(result)

    assert result.returncode == 2
    assert report["conflicts"][0]["classification"] == "new"
    assert any(item["rule"] == "L000" for item in report["errors"])


def test_review_missing_base_ref_is_an_explicit_input_error(tmp_path):
    init_repo(tmp_path)
    (tmp_path / "clean.view.lkml").write_text('view: clean { label: "Clean" }\n')
    commit_all(tmp_path, "baseline")

    result = run_review(tmp_path, "--base", "missing-ref", "--format", "json")
    report = json_report(result)

    assert result.returncode == 2
    assert report["status"] == "incomplete"
    assert report["baseline"]["commit"] is None
    assert report["errors"][0]["kind"] == "git"
    assert "missing-ref" in report["errors"][0]["message"]


def test_review_json_is_byte_deterministic_for_identical_inputs(tmp_path):
    init_repo(tmp_path)
    view = tmp_path / "users.view.lkml"
    view.write_text(
        'view: users { label: "Users" dimension: user_pk { primary_key: yes description: "User key" } }\n'
    )
    commit_all(tmp_path, "baseline")
    view.write_text(
        'view: users { label: "Users" dimension: user_pk { primary_key: yes description: "User key" } }\n# edit\n'
    )
    results = []
    for seed in ("1", "43"):
        env = os.environ.copy()
        env["PYTHONHASHSEED"] = seed
        results.append(
            subprocess.run(
                [sys.executable, "-m", "look_mate.cli", "review", "--format", "json"],
                cwd=tmp_path,
                capture_output=True,
                text=True,
                check=False,
                env=env,
                timeout=10,
            )
        )

    assert results[0].returncode == results[1].returncode == 0
    assert results[0].stdout == results[1].stdout


def test_review_config_drift_keeps_v003_result_but_exits_incomplete(tmp_path):
    init_repo(tmp_path)
    config = tmp_path / "lookmate.toml"
    config.write_text('[rules.D001]\npattern = "_pk$"\n')
    view = tmp_path / "users.view.lkml"
    view.write_text(
        'view: users { label: "Users" dimension: user_pk { primary_key: yes description: "User key" } }\n'
    )
    commit_all(tmp_path, "baseline")
    config.write_text('[rules.D001]\npattern = "_id$"\n')
    view.write_text(
        'view: users { label: "Users"\n'
        '  dimension: user_pk { primary_key: yes description: "User key" }\n'
        '  dimension: account_pk { primary_key: yes description: "Account key" }\n}\n'
    )

    result = run_review(tmp_path, "--format", "json")
    report = json_report(result)

    assert result.returncode == 2
    assert report["configuration"]["equal"] is False
    assert report["conflicts"][0]["classification"] == "new"
    assert any(
        item["code"] == "configuration_drift" for item in report["incomplete_reasons"]
    )


def test_review_keeps_skipped_checks_and_does_not_claim_clean(tmp_path):
    init_repo(tmp_path)
    view = tmp_path / "users.view.lkml"
    view.write_text(
        'view: users { label: "Users" dimension: user_pk { primary_key: yes description: "User key" } }\n'
    )
    commit_all(tmp_path, "baseline")
    view.write_text(
        'view: +users { dimension: account_pk { primary_key: yes description: "Account key" } }\n'
    )

    result = run_review(tmp_path, "--format", "json")
    report = json_report(result)

    assert result.returncode == 2
    assert report["status"] == "incomplete"
    assert any(item["rule"] == "V003" for item in report["skipped_checks"])
    assert any(item["code"] == "skipped_check" for item in report["incomplete_reasons"])


def test_review_does_not_call_conflict_resolved_after_parser_failure(tmp_path):
    init_repo(tmp_path)
    view = tmp_path / "users.view.lkml"
    view.write_text(
        'view: users { label: "Users"\n'
        '  dimension: user_pk { primary_key: yes description: "User key" }\n'
        '  dimension: account_pk { primary_key: yes description: "Account key" }\n}\n'
    )
    commit_all(tmp_path, "baseline conflict")
    view.write_text("view: users {\n")

    result = run_review(tmp_path, "--format", "json")
    report = json_report(result)

    assert result.returncode == 2
    assert report["conflicts"][0]["classification"] == "unclassified"
    assert report["conflicts"][0]["reason"] == "input_or_parse_error"
    assert any(item["rule"] == "L000" for item in report["errors"])


def test_review_rename_is_unpaired_and_never_resolves_old_conflict(tmp_path):
    init_repo(tmp_path)
    old = tmp_path / "users.view.lkml"
    old.write_text(
        'view: users { label: "Users"\n'
        '  dimension: user_pk { primary_key: yes description: "User key" }\n'
        '  dimension: account_pk { primary_key: yes description: "Account key" }\n}\n'
    )
    commit_all(tmp_path, "baseline conflict")
    git(tmp_path, "mv", "users.view.lkml", "accounts.view.lkml")

    result = run_review(tmp_path, "--format", "json")
    report = json_report(result)

    assert result.returncode == 2
    assert report["file_scope"][0]["change"] == "renamed"
    assert report["file_scope"][0]["rename_match"] == "identical_content"
    assert {item["classification"] for item in report["conflicts"]} == {"unclassified"}
    assert all(item.get("reason") == "unpaired_rename" for item in report["conflicts"])


def test_review_visibility_change_is_incomplete_not_a_v003_repair(tmp_path):
    init_repo(tmp_path)
    view = tmp_path / "users.view.lkml"
    view.write_text(
        'view: users { label: "Users"\n'
        '  dimension: user_pk { primary_key: yes description: "User key" }\n'
        '  dimension: account_pk { primary_key: yes description: "Account key" }\n}\n'
    )
    commit_all(tmp_path, "baseline conflict")
    view.write_text(
        'view: users { label: "Users" fields_hidden_by_default: yes\n'
        '  dimension: user_pk { primary_key: yes description: "User key" }\n'
        '  dimension: account_pk { primary_key: yes description: "Account key" }\n}\n'
    )

    result = run_review(tmp_path, "--format", "json")
    report = json_report(result)

    assert result.returncode == 2
    assert report["conflicts"][0]["classification"] == "existing"
    assert report["conflicts"][0]["detail"] == "unchanged"
    assert any(
        item["code"] == "visibility_change" for item in report["incomplete_reasons"]
    )


def test_review_uses_the_explicit_base_ref_instead_of_head(tmp_path):
    init_repo(tmp_path)
    view = tmp_path / "users.view.lkml"
    view.write_text(
        'view: users { label: "Users" dimension: user_pk { primary_key: yes description: "User key" } }\n'
    )
    base = commit_all(tmp_path, "base with one primary key")
    view.write_text(
        'view: users { label: "Users"\n'
        '  dimension: user_pk { primary_key: yes description: "User key" }\n'
        '  dimension: account_pk { primary_key: yes description: "Account key" }\n}\n'
    )
    commit_all(tmp_path, "first conflict")
    view.write_text(
        'view: users { label: "Users"\n'
        '  dimension: user_pk { primary_key: yes description: "User key" }\n'
        '  dimension: account_pk { primary_key: yes description: "Account key" }\n'
        '  dimension: tenant_pk { primary_key: yes description: "Tenant key" }\n}\n'
    )

    result = run_review(tmp_path, "--base", base, "--format", "json")
    report = json_report(result)

    assert result.returncode == 1
    assert report["baseline"]["commit"] == base
    assert report["conflicts"][0]["classification"] == "new"
    assert [
        member["name"] for member in report["conflicts"][0]["candidate"]["members"]
    ] == ["user_pk", "account_pk", "tenant_pk"]


def test_review_reports_changed_excluded_file_as_unanalysed(tmp_path):
    init_repo(tmp_path)
    (tmp_path / "lookmate.toml").write_text('exclude = ["generated/*.lkml"]\n')
    (tmp_path / "clean.view.lkml").write_text('view: clean { label: "Clean" }\n')
    commit_all(tmp_path, "baseline")
    generated = tmp_path / "generated" / "new.view.lkml"
    generated.parent.mkdir()
    generated.write_text(
        'view: generated { label: "Generated" dimension: user_pk { primary_key: yes } }\n'
    )

    result = run_review(tmp_path, "--format", "json")
    report = json_report(result)

    assert result.returncode == 2
    assert report["file_scope"][0]["candidate"]["path"] == "generated/new.view.lkml"
    assert report["file_scope"][0]["analysis"]["state"] == "skipped"
    assert any(item["code"] == "excluded_path" for item in report["incomplete_reasons"])


@pytest.mark.parametrize(
    ("excluded_path", "expected_skipped", "expected_analyzed"),
    [
        ("users.view.lkml", "baseline", "candidate"),
        ("accounts.view.lkml", "candidate", "baseline"),
    ],
)
def test_review_applies_excludes_per_rename_endpoint(
    tmp_path, excluded_path, expected_skipped, expected_analyzed
):
    init_repo(tmp_path)
    config = tmp_path / "lookmate.toml"
    old_path = tmp_path / "users.view.lkml"
    source = (
        'view: users { label: "Users"\n'
        '  dimension: user_pk { primary_key: yes description: "User key" }\n'
        '  dimension: account_pk { primary_key: yes description: "Account key" }\n}\n'
    )
    config.write_text(f'exclude = ["{excluded_path}"]\n')
    old_path.write_text(source)
    commit_all(tmp_path, f"baseline excludes {excluded_path}")
    git(tmp_path, "mv", "users.view.lkml", "accounts.view.lkml")

    result = run_review(tmp_path, "--format", "json")
    report = json_report(result)

    assert result.returncode == 2
    analysis = report["file_scope"][0]["analysis"]
    assert analysis["state"] == "partial"
    assert analysis[expected_skipped]["state"] == "skipped"
    assert analysis[expected_analyzed]["state"] == "analyzed"
    assert report["conflicts"][0][expected_analyzed] is not None
    assert report["conflicts"][0]["classification"] == "unclassified"
