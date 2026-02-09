from look_mate.rules.D001_primary_key_naming_convention import D001


def test_d001_pk_with_default_naming_convention_passes():
    rule = D001()
    parsed = {
        "views": [
            {"name": "v", "dimensions": [{"name": "user_id", "primary_key": "yes"}]}
        ]
    }
    violations = rule.run(parsed, "test.view.lkml", "")
    assert len(violations) == 1
    assert "does not match required pattern '_pk$'" in violations[0].message


def test_d001_pk_with_correct_naming_convention_passes():
    config = {"pattern": "_pk$"}
    rule = D001(config=config)

    parsed = {
        "views": [
            {"name": "users", "dimensions": [{"name": "user_pk", "primary_key": "yes"}]}
        ]
    }

    violations = rule.run(parsed, "test.view.lkml", "")
    assert len(violations) == 0


def test_d001_pk_with_incorrect_naming_convention_fails():
    config = {"pattern": "_pk$"}
    rule = D001(config=config)

    parsed = {
        "views": [
            {"name": "users", "dimensions": [{"name": "user_id", "primary_key": "yes"}]}
        ]
    }

    violations = rule.run(parsed, "test.view.lkml", "")
    assert len(violations) == 1
    assert "does not match required pattern '_pk$'" in violations[0].message
