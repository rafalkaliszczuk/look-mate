"""Base class for LookML lint rules."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any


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

    def _get_views(self, parsed: dict[str, Any]) -> list[dict[str, Any]]:
        views = parsed.get("views", [])
        if "view" in parsed and isinstance(parsed["view"], dict) and not views:
            views = [parsed["view"]]

        return [view for view in views if isinstance(view, dict)]

    def _get_dimensions(self, view: dict[str, Any]) -> list[dict[str, Any]]:
        return [
            dimension
            for dimension in view.get("dimensions", [])
            if isinstance(dimension, dict)
        ]

    def _get_measures(self, view: dict[str, Any]) -> list[dict[str, Any]]:
        return [
            measure for measure in view.get("measures", []) if isinstance(measure, dict)
        ]

    @abstractmethod
    def run(
        self,
        parsed: dict[str, Any],
        filename: str,
        source: str,
    ) -> list[LintViolation]:
        """
        Run this rule on parsed LookML (lkml.load result) and optional raw source.
        Return list of violations (empty if none).
        """
        ...
