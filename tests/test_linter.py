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
    invalid_source = "view: my_view {"  # invalid lookml
    linter = Linter(config=LookMateConfig())
    violations = linter.lint_string(invalid_source)

    assert len(violations) == 1
    assert violations[0].rule_code == "L000"
    assert "Parse error" in violations[0].message


def test_linter_without_valid_file_path_returns_file_not_found_error():
    invalid_path = "invalid/path/to/file.lkml"
    linter = Linter(config=LookMateConfig())
    violations = linter.lint_path(invalid_path)
    assert len(violations) == 1
    assert violations[0].rule_code == "L000"
    assert "File not found" in violations[0].message
