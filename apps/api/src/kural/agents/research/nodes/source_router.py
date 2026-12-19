"""Route each sub-question onto 2-4 available connectors."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from langchain_core.messages import HumanMessage
from pydantic import BaseModel, Field

from kural.agents.research.prompts import render_prompt
from kural.agents.research.state import ResearchState, SubQ
from kural.config import get_settings
from kural.connectors.registry import available_source_types
from kural.llm.budget import BudgetExceeded
from kural.llm.client import StructuredOutputError, structured

DEFAULT_SOURCES = ["web", "hn", "github"]


class RouterOut(BaseModel):
    sources: list[str] = Field(min_length=1, max_length=6)


def make_source_router(chat: Any) -> Callable[[ResearchState], dict[str, Any]]:
    def source_router(state: ResearchState) -> dict[str, Any]:
        available = available_source_types(get_settings())
        routed: list[dict[str, Any]] = []
        for raw in state.get("sub_questions") or []:
            subq = SubQ.model_validate(raw)
            picked = _route_one(chat, subq, available)
            routed.append(subq.model_copy(update={"sources": picked}).model_dump())
        return {"sub_questions": routed, "visited": ["source_router"]}

    return source_router


def _route_one(chat: Any, subq: SubQ, available: list[str]) -> list[str]:
    fallback = [key for key in DEFAULT_SOURCES if key in available] or available[:3]
    prompt = render_prompt(
        "source_router.j2",
        question=subq.question,
        perspective=subq.perspective,
        available=available,
    )
    try:
        result = structured(
            chat,
            RouterOut,
            [HumanMessage(content=prompt)],
            node="source_router",
        )
    except (BudgetExceeded, StructuredOutputError):
        return fallback[:4]
    allowed = [key for key in result.sources if key in available]
    # Keep unique order, clamp to 2-4 when possible.
    unique: list[str] = []
    for key in allowed:
        if key not in unique:
            unique.append(key)
    if len(unique) < 2:
        for key in fallback:
            if key not in unique:
                unique.append(key)
            if len(unique) >= 2:
                break
    return unique[:4] or fallback[:4]
