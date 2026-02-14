import lkml
from look_mate.rules.N001_snake_case_block_nodes import N001


def test_n001_snake_case_block_nodes_passes():
    source = """
    view: users {
        dimension: user_id {
            sql: ${TABLE}.user_id ;;
        }
    }
    explore: orders {
        join: order_items {
            sql: ${TABLE}.order_items ;;
        }
    }
    """
    parsed = lkml.parse(source)
    rule = N001()
    violations = rule.run(parsed, filename="test.view.lkml", source=source)
    assert len(violations) == 0


def test_n001_not_snake_case_block_nodes_fails():
    source = """
    view: users {
        dimension: UserId {
            sql: ${TABLE}.user_id ;;
        }
    }
    explore: orders {
        join: OrderItems {
            sql: ${TABLE}.order_items ;;
        }
    }
    """
    parsed = lkml.parse(source)
    rule = N001()
    violations = rule.run(parsed, filename="test.view.lkml", source=source)
    assert len(violations) == 2
    assert violations[0].rule_code == "N001"
    assert "should be snake_case" in violations[0].message
    assert violations[0].line == 3 or violations[0].line == 5
