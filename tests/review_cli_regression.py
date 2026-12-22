"""Exercise the installed review command against temporary offline Git repos."""

import json
import subprocess
import sys
import tempfile
from pathlib import Path


def run(cli: Path, cwd: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [str(cli), *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        check=False,
        timeout=10,
    )


def git(root: Path, *args: str) -> str:
    result = subprocess.run(
        ["git", *args], cwd=root, capture_output=True, text=True, check=True
    )
    return result.stdout.strip()


def init_repo(root: Path) -> None:
    root.mkdir(parents=True)
    git(root, "init", "-q")
    git(root, "config", "user.name", "Look Mate installed CLI regression")
    git(root, "config", "user.email", "look-mate-installed@example.invalid")


def commit(root: Path, message: str) -> None:
    git(root, "add", "--all")
    git(root, "commit", "-qm", message)


def report(result: subprocess.CompletedProcess[str]) -> dict:
    assert result.stderr == "", result.stderr
    value = json.loads(result.stdout)
    assert value["schema_version"] == 2
    assert set(value) == {
        "schema_version",
        "engine",
        "status",
        "exit_code",
        "baseline",
        "candidate",
        "file_scope",
        "configuration",
        "conflicts",
        "uncompared_findings",
        "skipped_checks",
        "errors",
        "incomplete_reasons",
    }
    assert value["engine"]["name"] == "look-mate"
    assert value["engine"]["version"] == "0.1.0"
    return value


def main() -> None:
    cli = Path(sys.argv[1]).resolve()
    with tempfile.TemporaryDirectory(prefix="look-mate-review-cli-") as temp_dir:
        root = Path(temp_dir)
        repo = root / "new-conflict"
        init_repo(repo)
        view = repo / "users.view.lkml"
        view.write_text(
            'view: users { label: "Users" dimension: user_pk { primary_key: yes description: "User key" } }\n',
            encoding="utf-8",
        )
        commit(repo, "baseline with one primary key")
        view.write_text(
            "# A line was added before the existing key.\n"
            'view: users { label: "Users"\n'
            '  dimension: account_pk { primary_key: yes description: "Account key" }\n'
            '  dimension: user_pk { primary_key: yes description: "User key" }\n}\n',
            encoding="utf-8",
        )

        conflict = run(cli, repo, "review", "--format", "json")
        conflict_report = report(conflict)
        repeated = run(cli, repo, "review", "--format", "json")
        assert conflict.returncode == 1, conflict.stdout
        assert conflict.stdout == repeated.stdout
        assert conflict_report["conflicts"][0]["classification"] == "new"
        assert (
            conflict_report["conflicts"][0]["added_members"][0]["name"] == "account_pk"
        )
        assert conflict_report["baseline"]["commit"] == git(repo, "rev-parse", "HEAD")

        clean_repo = root / "clean"
        init_repo(clean_repo)
        clean_view = clean_repo / "clean.view.lkml"
        clean_view.write_text(
            'view: clean { label: "Clean" dimension: clean_pk { primary_key: yes description: "Clean key" } }\n',
            encoding="utf-8",
        )
        commit(clean_repo, "clean baseline")
        clean_view.write_text(
            "# harmless comment\n"
            'view: clean { label: "Clean" dimension: clean_pk { primary_key: yes description: "Clean key" } }\n',
            encoding="utf-8",
        )
        clean = run(cli, clean_repo, "review", "--format", "json")
        clean_report = report(clean)
        assert clean.returncode == 0
        assert clean_report["status"] == "passed"
        assert clean_report["conflicts"] == []

        (clean_repo / "broken.view.lkml").write_text(
            "view: broken {\n", encoding="utf-8"
        )
        clean_view.write_text(
            'view: clean { label: "Clean"\n'
            '  dimension: clean_pk { primary_key: yes description: "Clean key" }\n'
            '  dimension: extra_pk { primary_key: yes description: "Extra key" }\n}\n',
            encoding="utf-8",
        )
        mixed = run(cli, clean_repo, "review", "--format", "json")
        mixed_report = report(mixed)
        assert mixed.returncode == 2
        assert mixed_report["conflicts"][0]["classification"] == "new"
        assert any(item["rule"] == "L000" for item in mixed_report["errors"])

        repair_repo = root / "repair"
        init_repo(repair_repo)
        repair_view = repair_repo / "users.view.lkml"
        repair_view.write_text(
            'view: users { label: "Users"\n'
            '  dimension: user_pk { primary_key: yes description: "User key" }\n'
            '  dimension: account_pk { primary_key: yes description: "Account key" }\n'
            '  measure: user_total { type: sum description: "Total users" }\n}\n',
            encoding="utf-8",
        )
        commit(repair_repo, "older conflict and measure finding")
        repair_view.write_text(
            'view: users { label: "Users"\n'
            '  dimension: user_pk { primary_key: yes description: "User key" }\n'
            '  measure: user_total { type: sum description: "Total users" }\n}\n',
            encoding="utf-8",
        )
        repaired = run(cli, repair_repo, "review", "--format", "json")
        repaired_report = report(repaired)
        assert repaired.returncode == 2
        assert repaired_report["conflicts"][0]["classification"] == "resolved"
        assert {item["rule"] for item in repaired_report["uncompared_findings"]} == {
            "M003"
        }
        assert {item["side"] for item in repaired_report["uncompared_findings"]} == {
            "baseline",
            "working_tree",
        }

        missing_base = run(
            cli, repair_repo, "review", "--base", "missing-ref", "--format", "json"
        )
        missing_report = report(missing_base)
        assert missing_base.returncode == 2
        assert missing_report["baseline"]["commit"] is None
        assert missing_report["errors"][0]["kind"] == "git"

        text_result = run(cli, clean_repo, "review")
        assert (
            text_result.returncode == 2
        )  # mixed parser and V003 results above remain in the worktree
        assert "Incomplete comparisons:" in text_result.stdout

    print("Installed review CLI offline regression passed.")


if __name__ == "__main__":
    main()
