from look_mate.registry import get_all_rules
from look_mate.rules.base import LintViolation
import lkml
from typing import Any
from pathlib import Path


class Linter:
    def __init__(self, config: Any = None):
        self.config = config or {}
        self.rules = [cls() for cls in get_all_rules()]

    def lint_string(self, source, filename="<string>") -> list[LintViolation]:
        try:
            parsed = lkml.parse(source)
        except Exception as e:
            return [
                LintViolation(
                    rule_code="L000",
                    message=f"Parse error: {e}",
                    filename=filename,
                    line=1,
                    severity="error",
                )
            ]

        violations = []
        for rule in self.rules:
            violations.extend(rule.run(parsed, filename, source))
        return violations

    def lint_path(self, path: str | Path) -> list[LintViolation]:
        path = Path(path)
        try:
            source = path.read_text(encoding="utf-8")
            return self.lint_string(source, filename=str(path))
        except FileNotFoundError:
            return [
                LintViolation(
                    rule_code="L000",
                    message=f"File not found: {path}",
                    filename=str(path),
                    line=1,
                    severity="error",
                )
            ]
