from look_mate.rules.base import Rule, LintViolation
from look_mate.registry import register_rule
from lkml.tree import DocumentNode


@register_rule
class D002(Rule):
    code = "D002"
    description = "Dimension should have a description"
    explanation = "Dimensions are the attributes users select in Explore. Providing descriptions helps business users understand exactly what data is being represented."
    good_example = """dimension: user_status {
    type: string
    description: "The current status of the user (e.g. Active, Pending, Deleted)"
    sql: ${TABLE}.status ;;
}"""
    bad_example = """dimension: user_status {
    type: string
    sql: ${TABLE}.status ;;
}"""
    config_options = {
        "ignore_hidden": "Ignore dimensions hidden by the view or field.",
    }

    def run(
        self, parsed: DocumentNode, filename: str, source: str
    ) -> list[LintViolation]:
        violations = []
        notified_views: set[int] = set()

        for view in self._get_views(parsed):
            view_name = view.name.value if view.name else "unnamed_view"
            fields = self._get_dimensions(view) + self._get_dimension_groups(view)

            for field in fields:
                if self._field_visibility_unknown(view, field):
                    notice = self._context_skip_notice(
                        view,
                        filename,
                        "dimension description and visibility checks",
                        notified_views,
                    )
                    if notice:
                        violations.append(notice)
                    continue
                if not self._field_is_visible(view, field):
                    continue

                field_name = (
                    field.name.value if field.name else f"unnamed_{field.type.value}"
                )
                field_type = field.type.value.replace("_", " ")

                description_parameter = self._get_parameter(field, "description")
                description = str(
                    description_parameter.value.value if description_parameter else ""
                )

                if not description.strip():
                    if description_parameter is None:
                        notice = self._context_skip_notice(
                            view,
                            filename,
                            "missing dimension description check",
                            notified_views,
                        )
                        if notice:
                            violations.append(notice)
                        else:
                            violations.append(
                                self._violation(
                                    message=f"View '{view_name}': {field_type} '{field_name}' should have a description",
                                    filename=filename,
                                    line=field.line_number,
                                )
                            )
                    else:
                        violations.append(
                            self._violation(
                                message=f"View '{view_name}': {field_type} '{field_name}' should have a description",
                                filename=filename,
                                line=field.line_number,
                            )
                        )

        return violations
