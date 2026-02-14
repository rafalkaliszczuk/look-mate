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
        "ignore_hidden": "Ignore hidden dimensions. Default is False.",
    }

    def run(
        self, parsed: DocumentNode, filename: str, source: str
    ) -> list[LintViolation]:
        violations = []
        ignore_hidden = self.config.get("ignore_hidden", False)

        for view in self._get_views(parsed):
            view_name = view.name.value if view.name else "unnamed_view"
            fields = self._get_dimensions(view) + self._get_dimension_groups(view)

            for field in fields:
                field_name = (
                    field.name.value if field.name else f"unnamed_{field.type.value}"
                )
                field_type = field.type.value.replace("_", " ")

                description = str(self._get_parameter_value(field, "description") or "")
                is_hidden = str(
                    self._get_parameter_value(field, "hidden") or "no"
                ).lower() in ("yes", "true")

                should_check = not is_hidden or not ignore_hidden

                if should_check and not description.strip():
                    violations.append(
                        self._violation(
                            message=f"View '{view_name}': {field_type} '{field_name}' should have a description",
                            filename=filename,
                            line=field.line_number,
                        )
                    )

        return violations
