from look_mate.rules.base import Rule, LintViolation
from look_mate import register_rule


@register_rule
class M001(Rule):
    code = "M001"
    description = "Measure should have type specified"

    def run(self, parsed: dict, filename: str, source: str) -> list[LintViolation]:
        violations = []
        for view in self._get_views(parsed):
            view_name = view.get("name", "unnamed_view")
            for measure in self._get_measures(view):
                measure_name = measure.get("name", "unnamed_measure")
                has_type = bool(measure.get("type"))

                if not has_type:
                    violations.append(
                        self._violation(
                            message=f"View '{view_name}': measure '{measure_name}' should have type specified",
                            filename=filename,
                        )
                    )
        return violations
