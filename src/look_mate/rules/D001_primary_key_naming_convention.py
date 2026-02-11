from look_mate.rules.base import Rule, LintViolation
import re
from look_mate import register_rule


@register_rule
class D001(Rule):
    code = "D001"
    description = "Primary key dimension should follow naming convention"

    def run(self, parsed: dict, filename: str, source: str) -> list[LintViolation]:
        violations = []
        for view in self._get_views(parsed):
            view_name = view.get("name", "unnamed_view")
            default_pattern = r"_pk$"
            pattern = self.config.get("pattern", default_pattern)

            for dimension in self._get_dimensions(view):
                dimension_name = dimension.get("name", "unnamed_dimension")
                is_pk = str(dimension.get("primary_key", "no")).lower() in (
                    "yes",
                    "true",
                )

                if is_pk:
                    if not re.search(pattern, dimension_name):
                        violations.append(
                            self._violation(
                                message=f"View '{view_name}': primary key dimension '{dimension_name}' does not match required pattern '{pattern}'",
                                filename=filename,
                            )
                        )
        return violations
