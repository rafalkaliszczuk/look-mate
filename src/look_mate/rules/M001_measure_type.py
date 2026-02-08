from look_mate.rules.base import Rule, LintViolation


class M001(Rule):
    code = "M001"
    description = "Measure should have type specified"

    def run(self, parsed: dict, filename: str, source: str) -> list[LintViolation]:
        violations = []
        views = parsed.get("views", [])
        for view in views:
            if not isinstance(view, dict):
                continue

            view_name = view.get("name", "unnamed_view")
            measures = view.get("measures", [])

            for measure in measures:
                if not isinstance(measure, dict):
                    continue

                measure_name = measure.get("name", "")
                has_type = bool(measure.get("type"))

                if not has_type:
                    violations.append(
                        self._violation(
                            message=f"View '{view_name}': measure {measure_name} should have type specified (e.g., sum, count, average)",
                            filename=filename,
                        )
                    )
        return violations
