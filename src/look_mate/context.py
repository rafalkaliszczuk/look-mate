"""Describe the model information available for a parsed view."""

from __future__ import annotations

from dataclasses import dataclass

from lkml.tree import BlockNode, ListNode, PairNode


@dataclass(frozen=True)
class ModelContext:
    """Local context that can be trusted without resolving model dependencies."""

    view_name: str
    incomplete_reason: str | None = None

    @classmethod
    def from_view(cls, view: BlockNode) -> ModelContext:
        view_name = view.name.value if view.name else "unnamed_view"
        if view_name.startswith("+"):
            return cls(
                view_name=view_name,
                incomplete_reason=(
                    "this view is a refinement and inherited properties or field visibility may be unknown"
                ),
            )

        if view.container and any(
            isinstance(item, (ListNode, PairNode)) and item.type.value == "extends"
            for item in view.container.items
        ):
            return cls(
                view_name=view_name,
                incomplete_reason=(
                    "this view extends another view and inherited properties or field visibility may be unknown"
                ),
            )

        return cls(view_name=view_name)
