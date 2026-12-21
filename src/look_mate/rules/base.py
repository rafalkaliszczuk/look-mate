"""Base class for LookML lint rules."""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Iterator
from dataclasses import dataclass
from typing import Any, Optional
from lkml.tree import DocumentNode, BlockNode, PairNode


@dataclass
class LintViolation:
    """A single lint violation reported by a rule."""

    rule_code: str
    message: str
    filename: str
    line: int
    line_end: int | None = None
    severity: str = "error"
    fixable: bool = False

    def __str__(self) -> str:
        loc = f"{self.filename}:{self.line}"
        return f"{loc} [{self.rule_code}] {self.message}"


class Rule(ABC):
    """Base class for a LookML lint rule. Similar to SQLFluff rule interface."""

    code: str = ""
    description: str = ""
    explanation: str = ""
    good_example: str = ""
    bad_example: str = ""
    config_options: dict[str, str] = {}

    def __init__(self, config: Any = None) -> None:
        self.config = config or {}

    def _violation(
        self,
        message: str,
        filename: str,
        line: int = 1,
        line_end: int | None = None,
        severity: str = "error",
        fixable: bool = False,
    ) -> LintViolation:
        return LintViolation(
            rule_code=self.code,
            message=message,
            filename=filename,
            line=line,
            line_end=line_end,
            severity=severity,
            fixable=fixable,
        )

    def _get_items_by_type(self, node: Any, item_type: str) -> list[BlockNode]:
        """Helper to get child blocks of a specific type (e.g. 'dimension')."""
        if not hasattr(node, "container") or not node.container:
            return []

        return [
            item
            for item in node.container.items
            if isinstance(item, BlockNode) and item.type.value == item_type
        ]

    def _get_views(self, parsed: DocumentNode) -> list[BlockNode]:
        return self._get_items_by_type(parsed, "view")

    def _get_dimensions(self, view: BlockNode) -> list[BlockNode]:
        return self._get_items_by_type(view, "dimension")

    def _get_dimension_groups(self, view: BlockNode) -> list[BlockNode]:
        return self._get_items_by_type(view, "dimension_group")

    def _get_measures(self, view: BlockNode) -> list[BlockNode]:
        return self._get_items_by_type(view, "measure")

    def _fields_to_check(
        self, view: BlockNode, fields: list[BlockNode]
    ) -> Iterator[BlockNode]:
        """Apply the view default only when a field omits hidden."""
        if not self.config.get("ignore_hidden", False):
            yield from fields
            return

        default = self._get_parameter_value(view, "fields_hidden_by_default") or "no"
        for field in fields:
            hidden = self._get_parameter_value(field, "hidden") or default
            if hidden.lower() not in ("yes", "true"):
                yield field

    def _get_explores(self, parsed: DocumentNode) -> list[BlockNode]:
        return self._get_items_by_type(parsed, "explore")

    def _get_parameter(self, node: BlockNode, param_name: str) -> Optional[PairNode]:
        """Helper to find a specific parameter (PairNode) inside a block."""
        if not node.container:
            return None
        for item in node.container.items:
            if isinstance(item, PairNode) and item.type.value == param_name:
                return item
        return None

    def _get_parameter_value(self, node: BlockNode, param_name: str) -> Optional[str]:
        """Helper to get the value of a parameter as a string."""
        param = self._get_parameter(node, param_name)
        return param.value.value if param else None

    @abstractmethod
    def run(
        self,
        parsed: DocumentNode,
        filename: str,
        source: str,
    ) -> list[LintViolation]:
        """
        Run this rule on parsed LookML AST and optional raw source.
        Return list of violations (empty if none).
        """
        ...
