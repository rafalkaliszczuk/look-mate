from look_mate.linter import Linter


def test_review_data_groups_each_conflict_and_keeps_all_key_locations():
    source = """view: users {
  dimension: user_pk {
    primary_key: yes
  }
  dimension: account_pk {
    primary_key: true
  }
  dimension: tenant_pk {
    primary_key: yes
  }
}
"""

    analysis = Linter().analyze_string(source, "users.view.lkml")

    assert len(analysis.review_findings) == 1
    conflict = analysis.review_findings[0]
    assert conflict.identity == ("users.view.lkml", "users", "V003")
    assert conflict.view_name == "users"
    assert conflict.location.path == "users.view.lkml"
    assert conflict.location.line == 1
    assert [member.identity for member in conflict.members] == [
        "user_pk",
        "account_pk",
        "tenant_pk",
    ]
    assert [member.name for member in conflict.members] == [
        "user_pk",
        "account_pk",
        "tenant_pk",
    ]
    assert [member.location.line for member in conflict.members] == [2, 5, 8]
    assert [
        (violation.rule_code, violation.line)
        for violation in analysis.violations
        if violation.rule_code == "V003"
    ] == [("V003", 5), ("V003", 8)]


def test_review_identity_survives_line_shifts_and_added_key_before_existing_key():
    baseline = """view: users {
  dimension: user_pk { primary_key: yes }
}
"""
    candidate = """# Existing user keys

view: users {
  dimension: account_pk { primary_key: yes }
  dimension: user_pk { primary_key: yes }
}
"""

    before = Linter().analyze_string(baseline, "users.view.lkml")
    after = Linter().analyze_string(candidate, "users.view.lkml")

    assert before.review_findings == ()
    assert len(after.review_findings) == 1
    conflict = after.review_findings[0]
    assert conflict.identity == ("users.view.lkml", "users", "V003")
    assert [(member.identity, member.location.line) for member in conflict.members] == [
        ("account_pk", 4),
        ("user_pk", 5),
    ]
    assert [item.line for item in after.violations if item.rule_code == "V003"] == [5]

    shifted = Linter().analyze_string("\n" + candidate, "users.view.lkml")
    assert shifted.review_findings[0].identity == conflict.identity
    assert [member.identity for member in shifted.review_findings[0].members] == [
        member.identity for member in conflict.members
    ]
    assert [member.location.line for member in shifted.review_findings[0].members] == [
        5,
        6,
    ]


def test_review_data_reports_one_conflict_per_view_and_omits_single_key_views():
    source = """view: users {
  dimension: user_pk { primary_key: yes }
  dimension: account_pk { primary_key: yes }
}
view: orders {
  dimension: order_pk { primary_key: yes }
  dimension: legacy_order_pk { primary_key: yes }
}
view: tenants {
  dimension: tenant_pk { primary_key: yes }
}
"""

    analysis = Linter().analyze_string(source, "models.view.lkml")

    assert [finding.identity for finding in analysis.review_findings] == [
        ("models.view.lkml", "users", "V003"),
        ("models.view.lkml", "orders", "V003"),
    ]


def test_repair_removes_structured_conflict():
    conflicting = """view: users {
  dimension: user_pk { primary_key: yes }
  dimension: account_pk { primary_key: yes }
}
"""
    repaired = """view: users {
  dimension: user_pk { primary_key: yes }
}
"""

    assert len(Linter().analyze_string(conflicting).review_findings) == 1
    assert Linter().analyze_string(repaired).review_findings == ()


def test_ambiguous_primary_key_names_have_no_stable_conflict_identity():
    source = """view: users {
  dimension: same_pk { primary_key: yes }
  dimension: same_pk { primary_key: yes }
}
"""

    first = Linter().analyze_string(source, "users.view.lkml").review_findings[0]
    second = Linter().analyze_string(source, "users.view.lkml").review_findings[0]

    assert first == second
    assert first.identity is None
    assert first.ambiguities == ("duplicate_primary_key_name",)
    assert [member.identity for member in first.members] == [None, None]
    assert [member.name for member in first.members] == ["same_pk", "same_pk"]


def test_unnamed_view_is_reported_as_ambiguous():
    source = """view: {
  dimension: first_pk { primary_key: yes }
  dimension: second_pk { primary_key: yes }
}
"""

    conflict = Linter().analyze_string(source, "users.view.lkml").review_findings[0]

    assert conflict.identity is None
    assert conflict.view_name is None
    assert conflict.ambiguities == ("unnamed_view",)
    assert [member.identity for member in conflict.members] == [
        "first_pk",
        "second_pk",
    ]


def test_duplicate_view_names_are_reported_as_ambiguous():
    source = """view: users {
  dimension: user_pk { primary_key: yes }
  dimension: account_pk { primary_key: yes }
}
view: users {
  dimension: billing_pk { primary_key: yes }
  dimension: shipping_pk { primary_key: yes }
}
"""

    conflicts = Linter().analyze_string(source, "users.view.lkml").review_findings

    assert len(conflicts) == 2
    assert all(conflict.identity is None for conflict in conflicts)
    assert all(
        conflict.ambiguities == ("duplicate_view_name",) for conflict in conflicts
    )


def test_incomplete_extended_view_keeps_skip_notice_and_has_no_conflict():
    source = """view: users {
  extends: base
  dimension: user_pk { primary_key: yes }
}
"""

    analysis = Linter().analyze_string(source, "users.view.lkml")
    repeated = Linter().analyze_string(source, "users.view.lkml")

    assert analysis == repeated
    assert analysis.review_findings == ()
    assert "V003" in {
        item.rule_code for item in analysis.violations if item.severity == "warning"
    }
