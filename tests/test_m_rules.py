from look_mate.rules.M001_measure_type import M001
from look_mate.rules.M002_measure_description import M002
from look_mate.rules.M003_measure_value_format import M003
import lkml


def test_m001_measure_without_type_fails():
    source = """
    view: sales {
        measure: total_revenue {
            sql: ${TABLE}.revenue ;;
        }
    }
    """
    parsed = lkml.parse(source)
    rule = M001()
    violations = rule.run(parsed, filename="test.view.lkml", source=source)

    assert len(violations) == 1
    assert violations[0].rule_code == "M001"
    assert "should have type" in violations[0].message


def test_m001_measure_with_type_passes():
    source = """
    view: sales {
        measure: total_revenue {
            sql: ${TABLE}.revenue ;;
            type: sum
        }
    }
    """
    parsed = lkml.parse(source)
    rule = M001()
    violations = rule.run(parsed, filename="test.view.lkml", source=source)
    assert len(violations) == 0


def test_m002_measure_without_description_fails():
    source = """
    view: sales {
        measure: total_revenue {
            sql: ${TABLE}.revenue ;;
        }
    }
    """
    parsed = lkml.parse(source)
    rule = M002()
    violations = rule.run(parsed, filename="test.view.lkml", source=source)
    assert len(violations) == 1
    assert violations[0].rule_code == "M002"
    assert "should have a description" in violations[0].message


def test_m002_measure_with_description_passes():
    source = """
    view: sales {
        measure: total_revenue {
            sql: ${TABLE}.revenue ;;
            description: "Total Revenue"
        }
    }
    """
    parsed = lkml.parse(source)
    rule = M002()
    violations = rule.run(parsed, filename="test.view.lkml", source=source)
    assert len(violations) == 0


def test_m002_hidden_measure_without_description_fails_when_not_ignored():
    config = {"ignore_hidden": False}
    rule = M002(config=config)
    source = """
    view: sales {
        measure: total_revenue {
            sql: ${TABLE}.revenue ;;
            hidden: yes
        }
    }
    """

    parsed = lkml.parse(source)
    violations = rule.run(parsed, filename="test.view.lkml", source=source)
    assert len(violations) == 1
    assert "should have a description" in violations[0].message
    assert violations[0].line == 3


def test_m002_hidden_measure_without_description_passes_when_ignored():
    config = {"ignore_hidden": True}
    rule = M002(config=config)
    source = """
    view: sales {
        measure: total_revenue {
            sql: ${TABLE}.revenue ;;
            hidden: yes
        }
    }
    """
    parsed = lkml.parse(source)
    violations = rule.run(parsed, filename="test.view.lkml", source=source)
    assert len(violations) == 0


def test_m003_measure_with_value_format__name_passes():
    source = """
    view: sales {
        measure: total_revenue {
            sql: ${TABLE}.revenue ;;
            value_format_name: usd
        }
    }
    """
    parsed = lkml.parse(source)
    rule = M003()
    violations = rule.run(parsed, filename="test.view.lkml", source=source)
    assert len(violations) == 0


def test_m003_measure_with_value_format_passes():
    source = """
    view: sales {
        measure: total_revenue {
            sql: ${TABLE}.revenue ;;
            value_format: "$0,000.00"
        }
    }
    """
    parsed = lkml.parse(source)
    rule = M003()
    violations = rule.run(parsed, filename="test.view.lkml", source=source)
    assert len(violations) == 0


def test_m003_measure_without_any_value_format_fails():
    source = """
    view: sales {
        measure: total_revenue {
            sql: ${TABLE}.revenue ;;
        }
    }
    """
    parsed = lkml.parse(source)
    rule = M003()
    violations = rule.run(parsed, filename="test.view.lkml", source=source)
    assert len(violations) == 1
    assert "should have a value format" in violations[0].message
    assert violations[0].line == 3


def test_m003_measure_without_any_value_format_passes_when_ignored():
    config = {"ignore_hidden": True}
    rule = M003(config=config)
    source = """
    view: sales {
        measure: total_revenue {
            sql: ${TABLE}.revenue ;;
            hidden: yes
        }
    }
    """
    parsed = lkml.parse(source)
    violations = rule.run(parsed, filename="test.view.lkml", source=source)
    assert len(violations) == 0


def test_m003_measure_without_any_value_format_fails_when_not_ignored():
    config = {"ignore_hidden": False}
    rule = M003(config=config)
    source = """
    view: sales {
        measure: total_revenue {
            sql: ${TABLE}.revenue ;;
            hidden: yes
        }
    }
    """
    parsed = lkml.parse(source)
    violations = rule.run(parsed, filename="test.view.lkml", source=source)
    assert len(violations) == 1
    assert "should have a value format" in violations[0].message
    assert violations[0].line == 3
