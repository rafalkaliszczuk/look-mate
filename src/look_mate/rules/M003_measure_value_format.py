from look_mate.rules.base import Rule, LintViolation
from look_mate.registry import register_rule
from lkml.tree import DocumentNode


@register_rule
class M003(Rule):
    code = "M003"
    description = "Supported numeric measures should have a nonblank value format"
    explanation = (
        "M003 checks measures with type count, sum, average, or number. At least one "
        "of value_format or value_format_name must contain a non-whitespace value. "
        "Measures with other types or no type are outside this rule."
    )
    good_example = """measure: total_sales {
    type: sum
    value_format_name: usd
    sql: ${TABLE}.sales ;;
}"""
    bad_example = """measure: average_order_value {
    type: average
    value_format: "   "
    sql: ${TABLE}.sales ;;
}"""
    supported_numeric_types = frozenset({"count", "sum", "average", "number"})
    config_options = {
        "ignore_hidden": "Ignore measures hidden by the view or field.",
    }

    def run(
        self, parsed: DocumentNode, filename: str, source: str
    ) -> list[LintViolation]:
        violations = []

        for view in self._get_views(parsed):
            view_name = view.name.value if view.name else "unnamed_view"
            for measure in self._fields_to_check(view, self._get_measures(view)):
                measure_name = measure.name.value if measure.name else "unnamed_measure"
                measure_type = self._get_parameter_value(measure, "type")
                if measure_type not in self.supported_numeric_types:
                    continue

                value_format_name = (
                    self._get_parameter_value(measure, "value_format_name") or ""
                )
                value_format = self._get_parameter_value(measure, "value_format") or ""

                if not value_format_name.strip() and not value_format.strip():
                    violations.append(
                        self._violation(
                            message=f"View '{view_name}': measure '{measure_name}' should have a value format",
                            filename=filename,
                            line=measure.line_number,
                        )
                    )
        return violations
