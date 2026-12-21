from look_mate.rules.base import Rule, LintViolation
from look_mate.registry import register_rule
from lkml.tree import DocumentNode


@register_rule
class M002(Rule):
    code = "M002"
    description = "Measure should have a description"
    explanation = "Measures represent calculated values. Clear descriptions are critical for business users to understand the logic behind the metrics they see in reports."
    good_example = """measure: count_orders {
    type: count
    description: "Total number of orders placed by customers"
}"""
    bad_example = """measure: count_orders {
    type: count
}"""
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
                        "measure description and visibility checks",
                        notified_views,
                    )
                    if notice:
                        violations.append(notice)
                    continue
                if not self._field_is_visible(view, measure):
                    continue

                measure_name = measure.name.value if measure.name else "unnamed_measure"
                description_parameter = self._get_parameter(measure, "description")
                description = str(
                    description_parameter.value.value if description_parameter else ""
                )
                if not description.strip():
                    if description_parameter is None:
                        notice = self._context_skip_notice(
                            view,
                            filename,
                            "missing measure description check",
                            notified_views,
                        )
                        if notice:
                            violations.append(notice)
                        else:
                            violations.append(
                                self._violation(
                                    message=f"View '{view_name}': measure '{measure_name}' should have a description",
                                    filename=filename,
                                    line=measure.line_number,
                                )
                            )
                    else:
                        violations.append(
                            self._violation(
                                message=f"View '{view_name}': measure '{measure_name}' should have a description",
                                filename=filename,
                                line=measure.line_number,
                            )
                        )
        return violations
