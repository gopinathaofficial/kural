"""Pack graph state."""

from __future__ import annotations

from typing import Annotated, Any, TypedDict


def merge_drafts(left: dict[str, Any], right: dict[str, Any]) -> dict[str, Any]:
    merged = dict(left or {})
    merged.update(right or {})
    return merged


class PackState(TypedDict, total=False):
    project_id: str
    report: dict[str, Any]
    brief: dict[str, Any]
    persona: dict[str, Any]
    kb_context: list[dict[str, Any]]
    formats: list[str]
    drafts: Annotated[dict[str, Any], merge_drafts]
    critiques: dict[str, Any]
    attempts: dict[str, int]
    sources: list[dict[str, Any]]
    performance_hints: list[str]
    perf_hints: dict[str, Any]
    rewrite: list[str]
    originality_flags: dict[str, Any]
