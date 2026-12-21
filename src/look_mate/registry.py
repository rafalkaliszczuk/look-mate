from __future__ import annotations
from typing import Type, TYPE_CHECKING
import pkgutil
import importlib
import look_mate.rules as rules_module

if TYPE_CHECKING:
    from look_mate.rules.base import Rule

_REGISTRY: list[Type[Rule]] = []


def register_rule(cls: Type[Rule]) -> Type[Rule]:
    """Decorator to register a rule class."""
    if cls in _REGISTRY:
        return cls

    for registered in _REGISTRY:
        if registered.code == cls.code:
            raise ValueError(
                f"Duplicate rule code '{cls.code}' for "
                f"{registered.__name__} and {cls.__name__}"
            )

    _REGISTRY.append(cls)
    return cls


def get_all_rules() -> list[Type[Rule]]:
    """
    Returns all registered rule classes.
    Imports rules dynamically to trigger @register_rule decorators.
    """
    for loader, module_name, is_package in pkgutil.iter_modules(rules_module.__path__):
        if module_name == "base":
            continue

        full_module_name = f"{rules_module.__name__}.{module_name}"
        importlib.import_module(full_module_name)
    return _REGISTRY


def get_rule_by_code(code: str) -> Type[Rule] | None:
    """Finds a rule class by its code (e.g. 'D001')."""
    for cls in get_all_rules():
        if cls.code == code:
            return cls
    return None
