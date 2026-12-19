"""Research subgraph state and the Pydantic shapes nodes exchange."""

from __future__ import annotations

import operator
from typing import Annotated, Any, Literal, TypedDict

from pydantic import BaseModel, Field


class Brief(BaseModel):
    topic: str
    audience: Literal["beginner", "intermediate", "senior"] = "intermediate"
    angle: str = "mental model"
    target_seconds: int = Field(default=45, ge=20, le=90)
    domain_tags: list[str] = Field(default_factory=list)
    must_include: list[str] = Field(default_factory=list)
    avoid: list[str] = Field(default_factory=list)
    questions: list[str] = Field(default_factory=list)


class SubQ(BaseModel):
    id: str
    question: str
    perspective: str
    search_queries: list[str] = Field(min_length=1, max_length=3)
    sources: list[str] = Field(default_factory=list)


class Plan(BaseModel):
    sub_questions: list[SubQ] = Field(min_length=1, max_length=7)


class Source(BaseModel):
    id: str
    url: str
    title: str = ""
    domain: str = ""
    score: float = 0.0
    excerpt: str = ""
    source_type: str = "web"
    engagement: dict[str, int] = Field(default_factory=dict)


class Note(BaseModel):
    claim: str
    evidence_quote: str
    source_id: str
    confidence: float = Field(default=0.5, ge=0, le=1)
    subq_id: str = ""


class NoteBatch(BaseModel):
    notes: list[Note] = Field(default_factory=list)


class Reflection(BaseModel):
    answered: bool
    follow_up_query: str | None = None


class KeyFact(BaseModel):
    claim: str
    source_ids: list[str] = Field(default_factory=list)
    support: Literal["supported", "weak", "unsupported"] | None = None


class ResearchReport(BaseModel):
    summary: str
    key_facts: list[KeyFact] = Field(default_factory=list)
    misconceptions: list[str] = Field(default_factory=list)
    analogies: list[str] = Field(default_factory=list)
    code_examples: list[str] = Field(default_factory=list)
    numbers_and_stats: list[str] = Field(default_factory=list)
    open_gaps: list[str] = Field(default_factory=list)


class FactVerdict(BaseModel):
    index: int
    support: Literal["supported", "weak", "unsupported"]
    reason: str = ""


class FactCheckResult(BaseModel):
    verdicts: list[FactVerdict] = Field(default_factory=list)


def merge_sources(left: list[dict[str, Any]], right: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Keep one source per id, preferring the longer excerpt."""
    by_id: dict[str, dict[str, Any]] = {}
    for item in [*left, *right]:
        sid = str(item.get("id") or "")
        if not sid:
            continue
        previous = by_id.get(sid)
        if previous is None or len(str(item.get("excerpt") or "")) >= len(
            str(previous.get("excerpt") or "")
        ):
            by_id[sid] = item
    return list(by_id.values())


class ResearchState(TypedDict, total=False):
    topic: str
    audience: str
    angle: str
    target_seconds: int
    run_id: str
    brief: dict[str, Any]
    sub_questions: list[dict[str, Any]]
    notes: Annotated[list[dict[str, Any]], operator.add]
    sources: Annotated[list[dict[str, Any]], merge_sources]
    iteration: int
    report: dict[str, Any]
    budget_used: dict[str, Any]
    force_synth: bool
    continue_gaps: bool
    visited: Annotated[list[str], operator.add]
