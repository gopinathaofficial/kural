"""Decide whether open gaps deserve another research wave."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from kural.agents.research.state import ResearchState, SubQ
from kural.config import Settings
from kural.llm.budget import current_budget


def make_gap_check(settings: Settings) -> Callable[[ResearchState], dict[str, Any]]:
    def gap_check(state: ResearchState) -> dict[str, Any]:
        report = state.get("report") or {}
        gaps = [str(gap) for gap in (report.get("open_gaps") or []) if str(gap).strip()]
        iteration = int(state.get("iteration") or 0)
        budget = current_budget()
        budget_left = budget is None or (budget.can_llm() and budget.can_search())
        can_loop = (
            bool(gaps)
            and (iteration + 1) < settings.max_research_iters
            and not state.get("force_synth")
            and budget_left
        )
        if not can_loop:
            return {"continue_gaps": False, "visited": ["gap_check"]}
        subqs = [_gap_subq(gap, iteration + 1, index) for index, gap in enumerate(gaps[:7])]
        return {
            "continue_gaps": True,
            "iteration": iteration + 1,
            "sub_questions": [item.model_dump() for item in subqs],
            "visited": ["gap_check"],
        }

    return gap_check


def _gap_subq(gap: str, iteration: int, index: int) -> SubQ:
    return SubQ(
        id=f"gap{iteration}-{index}",
        question=gap,
        perspective="open gap",
        search_queries=[gap, f"{gap} explained"],
    )
