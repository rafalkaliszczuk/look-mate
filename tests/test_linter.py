from look_mate.linter import Linter
from look_mate.config import LookMateConfig


def test_linter_with_valid_lookml_syntax_finds_violations():
    source = """
    view: my_view {
      sql_table_name: some_table ;;
    }
    """

    linter = Linter(config=LookMateConfig())
    violations = linter.lint_string(source, filename="test.view.lkml")

    assert len(violations) > 0
    assert any(v.rule_code == "V001" or v.rule_code == "M001" for v in violations)


def test_linter_with_invalid_lookml_syntax_returns_parse_error():
    invalid_source = (
        "view: my_view {\n  dimension: fine { type: string }\n}\n\nview: broken {"
    )
    linter = Linter(config=LookMateConfig())
    violations = linter.lint_string(invalid_source)

    assert len(violations) == 1
    assert violations[0].rule_code == "L000"
    assert "Parse error" in violations[0].message
    assert violations[0].line == 5


def test_linter_reports_unknown_parse_location_when_parser_does_not_provide_one(
    monkeypatch,
):
    def fail_without_location(_source):
        raise ValueError("parser failed without a location")

    monkeypatch.setattr("look_mate.linter.lkml.parse", fail_without_location)
    violations = Linter(config=LookMateConfig()).lint_string("not valid")

    assert len(violations) == 1
    assert violations[0].line is None
    assert "location unknown" in str(violations[0]).lower()


def test_refinement_skips_missing_measure_properties_with_reasons():
    source = """
view: +orders {
  measure: order_count {
    label: "Order Count"
  }
}
"""

    violations = Linter(config=LookMateConfig()).lint_string(source)

    assert {(item.rule_code, item.severity) for item in violations} == {
        ("V001", "warning"),
        ("V003", "warning"),
        ("M001", "warning"),
        ("M002", "warning"),
        ("M003", "warning"),
    }
    assert all("refinement" in item.message.lower() for item in violations)
    assert all("dependency resolution" in item.message.lower() for item in violations)


def test_extends_skips_unknown_missing_properties_but_keeps_local_violations():
    source = """
view: order_extensions {
  extends: [orders]
  dimension: bad_key {
    primary_key: yes
    hidden: no
  }
  measure: order_total {
    type: sum
    value_format: ""
    hidden: no
  }
}
"""

    violations = Linter(config=LookMateConfig()).lint_string(source)

    assert any(
        item.rule_code == "D001" and item.severity == "error" for item in violations
    )
    assert any(
        item.rule_code == "M003" and item.severity == "error" for item in violations
    )
    assert any(
        item.rule_code == "D002" and item.severity == "warning" for item in violations
    )
    assert any(
        item.rule_code == "M002" and item.severity == "warning" for item in violations
    )
    assert any(
        item.rule_code == "V001" and item.severity == "warning" for item in violations
    )
    assert any(
        item.rule_code == "V003" and item.severity == "warning" for item in violations
    )
    assert not any(item.rule_code == "M001" for item in violations)
    assert all(
        "extends" in item.message.lower()
        for item in violations
        if item.severity == "warning"
    )


def test_extends_with_unknown_hidden_state_skips_m003_value_format_check():
    source = """
view: order_extensions {
  extends: [orders]
  measure: order_total {
    type: sum
    value_format: ""
  }
}
"""

    violations = Linter(config=LookMateConfig()).lint_string(source)

    assert any(
        item.rule_code == "M003" and item.severity == "warning" for item in violations
    )
    assert not any(
        item.rule_code == "M003" and item.severity == "error" for item in violations
    )
    assert any("field visibility may be unknown" in item.message for item in violations)


def test_linter_without_valid_file_path_returns_file_not_found_error():
    invalid_path = "invalid/path/to/file.lkml"
    linter = Linter(config=LookMateConfig())
    violations = linter.lint_path(invalid_path)
    assert len(violations) == 1
    assert violations[0].rule_code == "L000"
    assert "File not found" in violations[0].message
