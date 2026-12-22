"""Structured findings used by local review comparisons."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TypeAlias


V003Identity: TypeAlias = tuple[str, str, str]


@dataclass(frozen=True)
class SourceLocation:
    """A source path and line used for navigation, never for identity."""

    path: str
    line: int | None


@dataclass(frozen=True)
class V003PrimaryKey:
    """One primary-key dimension participating in a V003 conflict."""

    identity: str | None
    name: str | None
    location: SourceLocation


@dataclass(frozen=True)
class V003Conflict:
    """All primary-key dimensions in one view with more than one key."""

    identity: V003Identity | None
    view_name: str | None
    location: SourceLocation
    members: tuple[V003PrimaryKey, ...]
    ambiguities: tuple[str, ...] = ()
