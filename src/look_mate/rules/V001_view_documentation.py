from look_mate.rules.base import Rule, LintViolation
from look_mate.registry import register_rule
from lkml.tree import DocumentNode


@register_rule
class V001(Rule):
    code = "V001"
    description = "View should have a documentation (description or label)"
    explanation = "Views group related data. Proper documentation (labels or descriptions) makes the Explore sidebar organized and easier for users to navigate."
    good_example = """view: orders {
    label: "Customer Orders"
    description: "Contains one row per order placed in the system"
    # ... dimensions and measures ...
}"""
    bad_example = """view: orders {
    # ... dimensions and measures ...
}"""
    config_options = {}

    def run(
        self, parsed: DocumentNode, filename: str, source: str
    ) -> list[LintViolation]:
        violations = []
        notified_views: set[int] = set()
        for view in self._get_views(parsed):
            view_name = view.name.value if view.name else "unnamed_view"

            has_description = bool(
                (self._get_parameter_value(view, "description") or "").strip()
            )
            has_label = bool((self._get_parameter_value(view, "label") or "").strip())
            has_label_short = bool(
                (self._get_parameter_value(view, "label_short") or "").strip()
            )

            if not (has_description or has_label or has_label_short):
                notice = self._context_skip_notice(
                    view, filename, "view documentation check", notified_views
                )
                if notice:
                    violations.append(notice)
                else:
                    violations.append(
                        self._violation(
                            message=f"View '{view_name}' should have documentation (description or label)",
                            filename=filename,
                            line=view.line_number,
                        )
                    )

        return violations
