"""Planner node: reasoner produces 4-7 sub-questions."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from langchain_core.messages import HumanMessage

from kural.agents.research.prompts import render_prompt
from kural.agents.research.state import Brief, Plan, ResearchState, SubQ
from kural.llm.budget import BudgetExceeded
from kural.llm.client import StructuredOutputError, structured


def make_planner(reasoner: Any) -> Callable[[ResearchState], dict[str, Any]]:
    def planner(state: ResearchState) -> dict[str, Any]:
        brief = Brief.model_validate(state.get("brief") or {"topic": state.get("topic") or ""})
        prompt = render_prompt("planner.j2", topic=brief.topic, brief=brief.model_dump())
        try:
            plan = structured(
                reasoner,
                Plan,
                [HumanMessage(content=prompt)],
                node="planner",
            )
        except BudgetExceeded:
            return {
                "sub_questions": [],
                "force_synth": True,
                "visited": ["planner"],
            }
        except StructuredOutputError:
            fallback = SubQ(
                id="q1",
                question=brief.topic,
                perspective="mental model",
                search_queries=[brief.topic, f"{brief.topic} explained"],
            )
            return {"sub_questions": [fallback.model_dump()], "visited": ["planner"]}
        return {
            "sub_questions": [item.model_dump() for item in plan.sub_questions],
            "visited": ["planner"],
        }

    return planner
