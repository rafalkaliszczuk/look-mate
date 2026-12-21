from look_mate.rules.base import Rule, LintViolation
from look_mate.registry import register_rule
from lkml.tree import DocumentNode


@register_rule
class V003(Rule):
    code = "V003"
    description = "View should have only one primary key"
    explanation = "Views should have only one primary key to avoid confusion and maintainability issues."
    good_example = """view: users {
        dimension: user_id {
            primary_key: yes
        }
    }
    """
    bad_example = """view: users {
        dimension: user_id {
            primary_key: yes
        }
        dimension: business_id {
            primary_key: yes
        }
    }
    """
    config_options = {}

    def run(
        self, parsed: DocumentNode, filename: str, source: str
    ) -> list[LintViolation]:
        violations = []
        notified_views: set[int] = set()

        for view in self._get_views(parsed):
            view_name = view.name.value if view.name else "unnamed_view"
            primary_keys = []
            for dimension in self._get_dimensions(view):
                primary_key_value = (
                    self._get_parameter_value(dimension, "primary_key") or "no"
                )
                is_primary_key = str(primary_key_value).lower() in ("yes", "true")
                if is_primary_key:
                    primary_keys.append(dimension)
            if len(primary_keys) > 1:
                primary_keys_names = ", ".join(
                    [
                        dimension.name.value if dimension.name else "unnamed_dimension"
                        for dimension in primary_keys
                    ]
                )
                for extra_primary_key in primary_keys[1:]:
                    violations.append(
                        self._violation(
                            message=f"View '{view_name}' should have only one primary key: {primary_keys_names}",
                            filename=filename,
                            line=extra_primary_key.line_number,
                        )
                    )
            else:
                notice = self._context_skip_notice(
                    view,
                    filename,
                    "primary-key uniqueness check",
                    notified_views,
                )
                if notice:
                    violations.append(notice)
        return violations
