from collections import Counter

from look_mate.rules.base import Rule, LintViolation
from look_mate.registry import register_rule
from look_mate.review import SourceLocation, V003Conflict, V003PrimaryKey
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

    def _primary_keys(self, view):
        primary_keys = []
        for dimension in self._get_dimensions(view):
            primary_key_value = (
                self._get_parameter_value(dimension, "primary_key") or "no"
            )
            if str(primary_key_value).lower() in ("yes", "true"):
                primary_keys.append(dimension)
        return primary_keys

    def review_findings(
        self, parsed: DocumentNode, filename: str
    ) -> tuple[V003Conflict, ...]:
        views = self._get_views(parsed)
        view_names = [view.name.value for view in views if view.name]
        view_name_counts = Counter(view_names)
        conflicts = []

        for view in views:
            primary_keys = self._primary_keys(view)
            if len(primary_keys) < 2:
                continue

            view_name = view.name.value if view.name else None
            names = [
                dimension.name.value if dimension.name else None
                for dimension in primary_keys
            ]
            name_counts = Counter(name for name in names if name is not None)
            ambiguities = set()

            if view_name is None:
                ambiguities.add("unnamed_view")
            elif view_name_counts[view_name] > 1:
                ambiguities.add("duplicate_view_name")
            if any(name is None for name in names):
                ambiguities.add("unnamed_primary_key")
            if any(count > 1 for count in name_counts.values()):
                ambiguities.add("duplicate_primary_key_name")

            members = tuple(
                V003PrimaryKey(
                    identity=(
                        name if name is not None and name_counts[name] == 1 else None
                    ),
                    name=name,
                    location=SourceLocation(filename, dimension.line_number),
                )
                for dimension, name in zip(primary_keys, names, strict=True)
            )
            identity = (
                (filename, view_name, self.code)
                if not ambiguities and view_name is not None
                else None
            )
            conflicts.append(
                V003Conflict(
                    identity=identity,
                    view_name=view_name,
                    location=SourceLocation(filename, view.line_number),
                    members=members,
                    ambiguities=tuple(sorted(ambiguities)),
                )
            )

        return tuple(conflicts)

    def run(
        self, parsed: DocumentNode, filename: str, source: str
    ) -> list[LintViolation]:
        violations = []
        notified_views: set[int] = set()

        for view in self._get_views(parsed):
            view_name = view.name.value if view.name else "unnamed_view"
            primary_keys = self._primary_keys(view)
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
