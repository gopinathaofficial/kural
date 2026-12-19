"""Normalize the user topic into a Brief. No LLM call."""

from __future__ import annotations

from typing import Any

from kural.agents.research.state import Brief, ResearchState


def intake(state: ResearchState) -> dict[str, Any]:
    topic = str(state.get("topic") or "").strip()
    audience_raw = str(state.get("audience") or "intermediate")
    if audience_raw == "beginner":
        audience: str = "beginner"
    elif audience_raw == "senior":
        audience = "senior"
    else:
        audience = "intermediate"
    seconds = int(state.get("target_seconds") or 45)
    seconds = min(90, max(20, seconds))
    brief = Brief.model_validate(
        {
            "topic": topic,
            "audience": audience,
            "angle": str(state.get("angle") or "mental model"),
            "target_seconds": seconds,
        }
    )
    if len(topic.split()) < 3:
        brief.questions = [
            "Who is the audience: beginner, intermediate, or senior?",
            "What angle should the reel take: interview prep, mental model, or a common gotcha?",
            "Anything that must be included or avoided?",
        ]
    return {
        "brief": brief.model_dump(),
        "iteration": int(state.get("iteration") or 0),
        "visited": ["intake"],
    }
