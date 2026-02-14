from look_mate.rules.base import Rule, LintViolation
from look_mate.registry import register_rule
from lkml.tree import DocumentNode


@register_rule
class V002(Rule):
    code = "V002"
    description = "Each view should be in its own file"
    explanation = "Each view should be in its own file to avoid confusion and maintainability issues."
    good_example = """
# File: my_view.view.lkml
view: my_view {
    label: "My beautiful view"
}

# File: my_other_view.view.lkml
view: my_other_view {
    label: "My other beautiful view"
}
"""
    bad_example = """
# File: my_view.view.lkml
view: my_view {
    label: "My beautiful view"
}
view: my_other_view {
    label: "My other beautiful view"
}"""
    config_options = {}

    def run(
        self, parsed: DocumentNode, filename: str, source: str
    ) -> list[LintViolation]:
        violations = []
        views = self._get_views(parsed)
        if len(views) > 1:
            all_view_names = ", ".join(
                [view.name.value if view.name else "unnamed_view" for view in views]
            )

            for extra_view in views[1:]:
                violations.append(
                    self._violation(
                        message=f"Found {len(views)} views in one file ({all_view_names}). Each view should have its own file.",
                        filename=filename,
                        line=extra_view.line_number,
                    )
                )

        return violations
