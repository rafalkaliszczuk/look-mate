from __future__ import annotations
from typing import Type
from look_mate.rules.base import Rule

_REGISTRY: list[Type[Rule]] = []


def register_rule(cls: Type[Rule]) -> Type[Rule]:
    if cls not in _REGISTRY:
        _REGISTRY.append(cls)
    return cls


def get_all_rules() -> list[Type[Rule]]:
    from look_mate.rules.V001_view_documentation import V001  # noqa: F401
    from look_mate.rules.M001_measure_type import M001  # noqa: F401
    from look_mate.rules.D001_primary_key_naming_convention import D001  # noqa: F401

    return _REGISTRY
