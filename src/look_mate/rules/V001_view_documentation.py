from look_mate.rules.base import Rule, LintViolation
from look_mate import register_rule


@register_rule
class V001(Rule):
    code = "V001"
    description = "View should have a documentation (description or label)"

    def run(self, parsed: dict, filename: str, source: str) -> list[LintViolation]:
        violations = []
        for view in self._get_views(parsed):
            view_name = view.get("name", "unnamed_view")

            has_description = bool(str(view.get("description") or "").strip())
            has_label = bool(str(view.get("label") or "").strip())
            has_label_short = bool(str(view.get("label_short") or "").strip())

            if not (has_description or has_label or has_label_short):
                violations.append(
                    self._violation(
                        message=f"View '{view_name}' should have documentation (description or label)",
                        filename=filename,
                    )
                )

        return violations
