from look_mate.rules.base import Rule, LintViolation
from look_mate.registry import register_rule
from lkml.tree import DocumentNode


@register_rule
class M003(Rule):
    code = "M003"
    description = "Measure should have a value format"
    explanation = "Numeric measures should have formatting (like currency or decimal precision) to ensure data is presented in a readable and professional way in Explore."
    good_example = """measure: total_sales {
    type: sum
    value_format_name: usd
    sql: ${TABLE}.sales ;;
}"""
    bad_example = """measure: total_sales {
    type: sum
    sql: ${TABLE}.sales ;;
}"""
    config_options = {
        "ignore_hidden": "Ignore hidden measures. Default is False.",
    }

    def run(
        self, parsed: DocumentNode, filename: str, source: str
    ) -> list[LintViolation]:
        violations = []
        ignore_hidden = self.config.get("ignore_hidden", False)

        for view in self._get_views(parsed):
            view_name = view.name.value if view.name else "unnamed_view"
            for measure in self._get_measures(view):
                measure_name = measure.name.value if measure.name else "unnamed_measure"
                is_hidden = str(
                    self._get_parameter_value(measure, "hidden") or "no"
                ).lower() in ("yes", "true")
                should_check = not is_hidden or not ignore_hidden

                value_format_name = (
                    self._get_parameter_value(measure, "value_format_name") or ""
                )
                value_format = self._get_parameter_value(measure, "value_format") or ""

                if should_check and not value_format_name and not value_format:
                    violations.append(
                        self._violation(
                            message=f"View '{view_name}': measure '{measure_name}' should have a value format",
                            filename=filename,
                            line=measure.line_number,
                        )
                    )
        return violations
