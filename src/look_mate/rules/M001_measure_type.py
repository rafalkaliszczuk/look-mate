from look_mate.rules.base import Rule, LintViolation
from look_mate.registry import register_rule
from lkml.tree import DocumentNode


@register_rule
class M001(Rule):
    code = "M001"
    description = "Measure should have type specified"
    explanation = "Measures must have a type (e.g. sum, count, average) to define how Looker should aggregate data. Without it, Looker cannot perform calculations."
    good_example = """measure: total_revenue {
    type: sum
    sql: ${TABLE}.revenue ;;
}"""
    bad_example = """measure: total_revenue {
    sql: ${TABLE}.revenue ;;
}"""
    config_options = {}

    def run(
        self, parsed: DocumentNode, filename: str, source: str
    ) -> list[LintViolation]:
        violations = []
        for view in self._get_views(parsed):
            view_name = view.name.value if view.name else "unnamed_view"
            for measure in self._get_measures(view):
                measure_name = measure.name.value if measure.name else "unnamed_measure"
                has_type = bool(self._get_parameter_value(measure, "type"))

                if not has_type:
                    violations.append(
                        self._violation(
                            message=f"View '{view_name}': measure '{measure_name}' should have type specified",
                            filename=filename,
                            line=measure.line_number,
                        )
                    )
        return violations
