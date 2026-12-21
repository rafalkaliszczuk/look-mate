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
        notified_views: set[int] = set()

        for view in self._get_views(parsed):
            view_name = view.name.value if view.name else "unnamed_view"
            for measure in self._get_measures(view):
                if self._field_visibility_unknown(view, measure):
                    notice = self._context_skip_notice(
                        view,
                        filename,
                        "measure value-format and visibility checks",
                        notified_views,
                    )
                    if notice:
                        violations.append(notice)
                    continue
                if not self._field_is_visible(view, measure):
                    continue

                measure_name = measure.name.value if measure.name else "unnamed_measure"
                measure_type = self._get_parameter_value(measure, "type")
                if measure_type not in self.supported_numeric_types:
                    if self._get_parameter(measure, "type") is None:
                        notice = self._context_skip_notice(
                            view,
                            filename,
                            "inherited measure type and value format check",
                            notified_views,
                        )
                        if notice:
                            violations.append(notice)
                    continue

                value_format_name_parameter = self._get_parameter(
                    measure, "value_format_name"
                )
                value_format_parameter = self._get_parameter(measure, "value_format")
                value_format_name = (
                    value_format_name_parameter.value.value
                    if value_format_name_parameter
                    else ""
                )
                value_format = (
                    value_format_parameter.value.value if value_format_parameter else ""
                )

                if not value_format_name.strip() and not value_format.strip():
                    if (
                        value_format_name_parameter is None
                        and value_format_parameter is None
                    ):
                        notice = self._context_skip_notice(
                            view,
                            filename,
                            "missing measure value format check",
                            notified_views,
                        )
                        if notice:
                            violations.append(notice)
                        else:
                            violations.append(
                                self._violation(
                                    message=f"View '{view_name}': measure '{measure_name}' should have a value format",
                                    filename=filename,
                                    line=measure.line_number,
                                )
                            )
                    else:
                        violations.append(
                            self._violation(
                                message=f"View '{view_name}': measure '{measure_name}' should have a value format",
                                filename=filename,
                                line=measure.line_number,
                            )
                        )
        return violations
