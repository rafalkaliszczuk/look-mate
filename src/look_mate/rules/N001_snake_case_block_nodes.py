from look_mate.rules.base import Rule, LintViolation
from look_mate.registry import register_rule
from lkml.tree import DocumentNode, BlockNode
import re


@register_rule
class N001(Rule):
    """
    Rule to enforce snake_case naming convention for LookML objects.

    This rule checks dimensions, measures, dimension_groups, filters,
    parameters in views, and joins in explores.
    """

    code = "N001"
    description = "Field and join names should be snake_case"
    explanation = (
        "Looker best practices (and Google Cloud standards) recommend using snake_case "
        "for all technical names. Use labels for human-readable display names."
    )
    good_example = """
    view: users {
        dimension: user_id { ... }
        measure: total_revenue { ... }
    }
    explore: orders {
        join: order_items { ... }
    }
    """
    bad_example = """
    view: users {
        dimension: UserId { ... }
        measure: "Total Revenue" { ... }
    }
    explore: orders {
        join: OrderItems { ... }
    }
    """
    config_options = {}

    SNAKE_CASE_PATTERN = r"^[a-z][a-z0-9_]*$"

    def run(
        self, parsed: DocumentNode, filename: str, source: str
    ) -> list[LintViolation]:
        violations: list[LintViolation] = []
        re_snake = re.compile(self.SNAKE_CASE_PATTERN)

        view_child_types = [
            "dimension",
            "dimension_group",
            "measure",
            "filter",
            "parameter",
        ]

        for view in self._get_views(parsed):
            view_name = view.name.value if view.name else "unnamed_view"
            for child_type in view_child_types:
                for node in self._get_items_by_type(view, child_type):
                    self._check_node_name(
                        node,
                        child_type,
                        filename,
                        violations,
                        re_snake,
                        "View",
                        view_name,
                    )

        explores = self._get_items_by_type(parsed, "explore")
        for explore in explores:
            explore_name = explore.name.value if explore.name else "unnamed_explore"
            for join in self._get_items_by_type(explore, "join"):
                self._check_node_name(
                    join,
                    "join",
                    filename,
                    violations,
                    re_snake,
                    "Explore",
                    explore_name,
                )

        return violations

    def _check_node_name(
        self,
        node: BlockNode,
        node_type: str,
        filename: str,
        violations: list[LintViolation],
        regex: re.Pattern,
        parent_type: str,
        parent_name: str,
    ):
        """Helper to validate a node name against the snake_case regex."""
        if not node.name:
            return

        name_value = node.name.value
        if not regex.match(name_value):
            violations.append(
                self._violation(
                    message=f"{parent_type} '{parent_name}': {node_type.capitalize()} name '{name_value}' should be snake_case.",
                    filename=filename,
                    line=node.name.line_number,
                )
            )
