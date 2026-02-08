from look_mate.rules.base import Rule, LintViolation


class V001(Rule):
    code = "V001"
    description = "View should have a documentation (description or label)"

    def run(self, parsed: dict, filename: str, source: str) -> list[LintViolation]:
        violations = []
        views = parsed.get("views", [])
        for view in views:
            if not isinstance(view, dict):
                continue

            view_name = view.get("name", "")
            has_description = bool(view.get("description", "").strip())
            has_label = bool(view.get("label", "").strip())
            has_label_short = bool(view.get("label_short", "").strip())

            if not (has_description or has_label or has_label_short):
                violations.append(
                    self._violation(
                        message=f"View {view_name} should have a documentation (description or label)",
                        filename=filename,
                    )
                )

        return violations
