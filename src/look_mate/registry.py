from __future__ import annotations
from typing import Type, TYPE_CHECKING

if TYPE_CHECKING:
    from look_mate.rules.base import Rule

_REGISTRY: list[Type[Rule]] = []


def register_rule(cls: Type[Rule]) -> Type[Rule]:
    """Decorator to register a rule class."""
    if cls not in _REGISTRY:
        _REGISTRY.append(cls)
    return cls


def get_all_rules() -> list[Type[Rule]]:
    """
    Returns all registered rule classes.
    Imports rules dynamically to trigger @register_rule decorators.
    """
    # Dynamic import of rules to ensure they are registered
    import look_mate.rules.V001_view_documentation  # noqa: F401
    import look_mate.rules.M001_measure_type  # noqa: F401
    import look_mate.rules.D001_primary_key_naming_convention  # noqa: F401
    import look_mate.rules.D002_dimension_description  # noqa: F401
    import look_mate.rules.M002_measure_description  # noqa: F401
    import look_mate.rules.M003_measure_value_format  # noqa: F401

    return _REGISTRY


def get_rule_by_code(code: str) -> Type[Rule] | None:
    """Finds a rule class by its code (e.g. 'D001')."""
    for cls in get_all_rules():
        if cls.code == code:
            return cls
    return None
