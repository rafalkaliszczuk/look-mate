from look_mate.rules.M001_measure_type import M001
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
