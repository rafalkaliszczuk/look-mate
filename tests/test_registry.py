import sys

import look_mate.registry as registry
import look_mate.rules as rules_module
import pytest
from look_mate import get_all_rules
from look_mate.config import LookMateConfig
from look_mate.linter import Linter


def test_registered_rule_codes_are_unique_and_have_activation_defaults():
    rules = get_all_rules()
    rule_codes = [rule.code for rule in rules]
    defaults = LookMateConfig().rules

    assert len(rule_codes) == len(set(rule_codes))
    assert set(defaults) == set(rule_codes)
    assert all(isinstance(defaults[code].enabled, bool) for code in rule_codes)
    assert defaults["D002"].enabled is True
    assert defaults["M002"].enabled is True
    assert defaults["M003"].enabled is True
    assert defaults["D002"].ignore_hidden is True
    assert defaults["M002"].ignore_hidden is True
    assert defaults["M003"].ignore_hidden is True

    active_rules = {rule.code: rule for rule in Linter().rules}
    assert all(
        active_rules[code].config["ignore_hidden"] is defaults[code].ignore_hidden
        for code in ("D002", "M002", "M003")
    )


def test_minimal_rule_is_discovered_activated_and_can_be_deactivated(
    tmp_path, monkeypatch
):
    get_all_rules()
    original_registry = list(registry._REGISTRY)
    module_name = f"test_discovered_rule_{tmp_path.name.replace('-', '_')}"
    module_path = tmp_path / f"{module_name}.py"
    module_path.write_text(
        """
from look_mate.registry import register_rule
from look_mate.rules.base import Rule

@register_rule
class TestRule(Rule):
    code = "T900"

    def run(self, parsed, filename, source):
        return [self._violation("test diagnostic", filename=filename)]
"""
    )
    monkeypatch.setattr(
        rules_module,
        "__path__",
        [*rules_module.__path__, str(tmp_path)],
    )

    try:
        discovered = get_all_rules()
        test_rule = next(rule for rule in discovered if rule.code == "T900")
        source = "view: orders {}"

        active = Linter(config={"rules": {"T900": {"enabled": True}}})
        active_violations = active.lint_string(source)
        assert any(
            violation.rule_code == "T900" and violation.message == "test diagnostic"
            for violation in active_violations
        )

        inactive = Linter(config={"rules": {"T900": {"enabled": False}}})
        assert all(
            violation.rule_code != "T900" for violation in inactive.lint_string(source)
        )
        assert test_rule in discovered
    finally:
        registry._REGISTRY[:] = original_registry
        sys.modules.pop(f"{rules_module.__name__}.{module_name}", None)


def test_register_rule_rejects_duplicate_codes_clearly(monkeypatch):
    monkeypatch.setattr(registry, "_REGISTRY", [])

    class FirstRule:
        code = "T901"

    class DuplicateRule:
        code = "T901"

    registry.register_rule(FirstRule)

    with pytest.raises(ValueError, match="Duplicate rule code 'T901'"):
        registry.register_rule(DuplicateRule)


def test_registry_contains_basic_rules():
    rules = get_all_rules()

    assert len(rules) >= 3

    rule_codes = {r.code for r in rules}
    assert "V001" in rule_codes
    assert "M001" in rule_codes
    assert "D001" in rule_codes
