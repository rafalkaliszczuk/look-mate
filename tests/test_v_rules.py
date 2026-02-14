from look_mate.rules.V001_view_documentation import V001
from look_mate.rules.V002_one_view_per_file import V002
from look_mate.rules.V003_one_primary_key_per_view import V003
import lkml


def test_v001_view_without_docs_fails():
    source = """
    view: my_view {
        sql_table_name: my_table ;;
    }
    """
    parsed = lkml.parse(source)
    rule = V001()
    violations = rule.run(parsed, filename="test.view.lkml", source=source)
    assert len(violations) == 1
    assert violations[0].rule_code == "V001"


def test_v001_view_with_label_passes():
    source = """
    view: my_view {
        label: "My beautiful view"
    }
    """
    parsed = lkml.parse(source)
    rule = V001()
    violations = rule.run(parsed, filename="test.view.lkml", source=source)
    assert len(violations) == 0


def test_v001_view_with_label_short_passes():
    source = """
    view: my_view {
        label_short: "Short label"
    }
    """
    parsed = lkml.parse(source)
    rule = V001()
    violations = rule.run(parsed, filename="test.view.lkml", source=source)
    assert len(violations) == 0


def test_v001_view_with_description_passes():
    source = """
    view: my_view {
        description: "My beautiful view"
    }
    """
    parsed = lkml.parse(source)
    rule = V001()
    violations = rule.run(parsed, filename="test.view.lkml", source=source)
    assert len(violations) == 0


def test_v002_one_view_per_file_passes():
    source = """
    view: my_view {
        label: "My beautiful view"
    }
    """
    parsed = lkml.parse(source)
    rule = V002()
    violations = rule.run(parsed, filename="test.view.lkml", source=source)
    assert len(violations) == 0


def test_v002_multiple_views_per_file_fails():
    source = """
    view: my_view {
        label: "My beautiful view"
    }
    view: my_other_view {
        label: "My other beautiful view"
    }
    """
    parsed = lkml.parse(source)
    rule = V002()
    violations = rule.run(parsed, filename="test.view.lkml", source=source)
    assert len(violations) == 1
    assert violations[0].rule_code == "V002"
    assert (
        violations[0].message
        == "Found 2 views in one file (my_view, my_other_view). Each view should have its own file."
    )
    assert violations[0].line == 5


def test_v003_only_one_primary_key_per_view_passes():
    rule = V003()

    source = """
    view: users {
        dimension: user_id {
            primary_key: yes
        }
    }
    """
    parsed = lkml.parse(source)
    violations = rule.run(parsed, "test.view.lkml", source)
    assert len(violations) == 0


def test_v003_multiple_primary_keys_per_view_fails():
    rule = V003()

    source = """
    view: users {
        dimension: user_id {
            primary_key: yes
        }
        dimension: business_id {
            primary_key: yes
        }
    }
    """
    parsed = lkml.parse(source)
    violations = rule.run(parsed, "test.view.lkml", source)
    assert len(violations) == 1
    assert "should have only one primary key" in violations[0].message
    assert violations[0].line == 6
