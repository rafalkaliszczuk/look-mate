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
                description = str(
                    self._get_parameter_value(measure, "description") or ""
                )
                is_hidden = str(
                    self._get_parameter_value(measure, "hidden") or "no"
                ).lower() in ("yes", "true")
                should_check = not is_hidden or not ignore_hidden
                if should_check and not description.strip():
                    violations.append(
                        self._violation(
                            message=f"View '{view_name}': measure '{measure_name}' should have a description",
                            filename=filename,
                            line=measure.line_number,
                        )
                    )
        return violations
