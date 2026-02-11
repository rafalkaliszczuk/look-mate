from look_mate import get_all_rules


def test_registry_contains_basic_rules():
    rules = get_all_rules()

    assert len(rules) >= 3

    rule_codes = {r.code for r in rules}
    assert "V001" in rule_codes
    assert "M001" in rule_codes
    assert "D001" in rule_codes
