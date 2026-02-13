from look_mate.rules.D001_primary_key_naming_convention import D001
from look_mate.rules.D002_dimension_description import D002
import lkml


def test_d001_pk_with_default_naming_convention_passes():
    rule = D001()
    source = """
    view: v {
      dimension: user_pk {
        primary_key: yes
      }
    }
    """
    parsed = lkml.parse(source)

    violations = rule.run(parsed, "test.view.lkml", source)
    assert len(violations) == 0


def test_d001_pk_with_correct_naming_convention_passes():
    config = {"pattern": "_pk$"}
    rule = D001(config=config)

    source = """
    view: users {
        dimension: user_pk {
            primary_key: yes
        }
    }
    """
    parsed = lkml.parse(source)

    violations = rule.run(parsed, "test.view.lkml", source)
    assert len(violations) == 0


def test_d001_pk_with_incorrect_naming_convention_fails():
    config = {"pattern": "_pk$"}
    rule = D001(config=config)

    source = """
    view: users {
        dimension: user_id {
            primary_key: yes
        }
    }
    """
    parsed = lkml.parse(source)

    violations = rule.run(parsed, "test.view.lkml", source)
    assert len(violations) == 1
    assert "does not match required pattern '_pk$'" in violations[0].message
    assert violations[0].line == 3


def test_d002_dimension_without_description_fails():
    rule = D002()

    source = """
    view: users {
        dimension: user_id {
            primary_key: yes
        }
    }
    """

    parsed = lkml.parse(source)
    violations = rule.run(parsed, "test.view.lkml", source)
    assert len(violations) == 1
    assert "should have a description" in violations[0].message
    assert violations[0].line == 3


def test_d002_dimension_group_without_description_fails():
    rule = D002()

    source = """
    view: users {
        dimension_group: created {
            type: time
            timeframes: [raw, time, date, week, month, quarter, year]
            sql: ${TABLE}.created_at ;;
        }
    }
    """

    parsed = lkml.parse(source)
    violations = rule.run(parsed, "test.view.lkml", source)
    assert len(violations) == 1
    assert (
        "dimension group 'created' should have a description" in violations[0].message
    )
    assert violations[0].line == 3


def test_d002_dimension_group_with_description_passes():
    rule = D002()

    source = """
    view: users {
        dimension_group: created {
            type: time
            description: "When the user was created"
            timeframes: [raw, time, date, week, month, quarter, year]
            sql: ${TABLE}.created_at ;;
        }
    }
    """

    parsed = lkml.parse(source)
    violations = rule.run(parsed, "test.view.lkml", source)
    assert len(violations) == 0


def test_d002_dimension_with_description_passes():
    rule = D002()

    source = """
    view: users {
        dimension: user_id {
            primary_key: yes
            description: "Description"
        }
    }
    """
    parsed = lkml.parse(source)
    violations = rule.run(parsed, "test.view.lkml", source)
    assert len(violations) == 0


def test_d002_hidden_dimension_without_description_passes_when_ignored():
    config = {"ignore_hidden": True}
    rule = D002(config=config)

    source = """
    view: users {
        dimension: user_id {
            primary_key: yes
            hidden: yes
        }
    }
    """

    parsed = lkml.parse(source)
    violations = rule.run(parsed, "test.view.lkml", source)
    assert len(violations) == 0


def test_d002_hidden_dimension_without_description_fails_when_not_ignored():
    config = {"ignore_hidden": False}
    rule = D002(config=config)

    source = """
    view: users {
        dimension: user_id {
            primary_key: yes
            hidden: yes
        }
    }
    """

    parsed = lkml.parse(source)
    violations = rule.run(parsed, "test.view.lkml", source)
    assert len(violations) == 1
    assert "should have a description" in violations[0].message
    assert violations[0].line == 3
