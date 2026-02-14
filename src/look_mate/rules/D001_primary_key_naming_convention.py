from look_mate.rules.base import Rule, LintViolation
import re
from look_mate.registry import register_rule
from lkml.tree import DocumentNode


@register_rule
class D001(Rule):
    code = "D001"
    description = "Primary key dimension should follow naming convention"
    explanation = "Primary keys should be clearly identifiable (e.g. by a _pk suffix) to ensure reliable joins and easy identification of unique records across different views."
    good_example = """dimension: user_pk {
    primary_key: yes
    type: string
    sql: ${TABLE}.id ;;
}"""
    bad_example = """dimension: user {
    primary_key: yes
    type: string
    sql: ${TABLE}.id ;;
}"""

    config_options = {
        "pattern": "Regular expression pattern for primary key dimensions. Default is '_pk$'.",
    }

    def run(
        self, parsed: DocumentNode, filename: str, source: str
    ) -> list[LintViolation]:
        violations = []
        for view in self._get_views(parsed):
            view_name = view.name.value if view.name else "unnamed_view"
            default_pattern = r"_pk$"
            pattern = self.config.get("pattern", default_pattern)

            for dimension in self._get_dimensions(view):
                dimension_name = (
                    dimension.name.value if dimension.name else "unnamed_dimension"
                )
                pk_value = self._get_parameter_value(dimension, "primary_key") or "no"
                is_pk = str(pk_value).lower() in (
                    "yes",
                    "true",
                )

                if is_pk:
                    if not re.search(pattern, dimension_name):
                        violations.append(
                            self._violation(
                                message=f"View '{view_name}': primary key dimension '{dimension_name}' does not match required pattern '{pattern}'",
                                filename=filename,
                                line=dimension.line_number,
                            )
                        )
        return violations
