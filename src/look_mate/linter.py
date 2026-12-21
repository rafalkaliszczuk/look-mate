from look_mate.registry import get_all_rules
from look_mate.rules.base import LintViolation
from look_mate.config import resolve_config, LookMateConfig
import lkml
from typing import Optional
from pathlib import Path
import re


def _parse_error_line(error: Exception) -> int | None:
    """Return the parser's line when exposed, or None when it is unavailable."""
    line = getattr(error, "lineno", None)
    if isinstance(line, int) and line > 0:
        return line

    match = re.search(r"\bon line\s+(\d+)\b", str(error), re.IGNORECASE)
    return int(match.group(1)) if match else None


class Linter:
    def __init__(self, config: Optional[LookMateConfig | dict] = None):
        # If config is already a LookMateConfig, use it.
        # If it's a dict (CLI overrides), resolve it.
        if isinstance(config, LookMateConfig):
            self.config = config
        else:
            self.config = resolve_config(config)

        self.rules = []
        for cls in get_all_rules():
            rule_cfg = self.config.rules.get(cls.code)
            # Initialize only enabled rules with their specific config
            if rule_cfg and rule_cfg.enabled:
                self.rules.append(cls(config=rule_cfg.model_dump()))

    def lint_string(
        self, source: str, filename: str = "<string>"
    ) -> list[LintViolation]:
        try:
            parsed = lkml.parse(source)
        except Exception as e:
            line = _parse_error_line(e)
            location = f"line {line}" if line is not None else "location unknown"
            return [
                LintViolation(
                    rule_code="L000",
                    message=f"Parse error ({location}): {e}",
                    filename=filename,
                    line=line,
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
