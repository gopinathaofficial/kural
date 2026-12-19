"""Load report, persona, knowledge-base chunks, and optional performance hints."""

from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from kural.agents.pack.state import PackState
from kural.db.models import Project, ReportRow, Run
from kural.kb.persona import load_persona
from kural.kb.search import top_chunks_for_topic


def make_context(session: Session | None) -> Any:
    def context(state: PackState) -> dict[str, Any]:
        brief = dict(state.get("brief") or {})
        report = dict(state.get("report") or {})
        persona = dict(state.get("persona") or {})
        kb_context = list(state.get("kb_context") or [])
        sources = list(state.get("sources") or [])
        hints = list(state.get("performance_hints") or [])
        project_id = str(state.get("project_id") or "")
        if session is not None and project_id:
            project = session.get(Project, project_id)
            if project is not None:
                brief = {**dict(project.brief or {}), **brief}
                brief.setdefault("topic", project.title)
                brief.setdefault("audience", "intermediate")
                run = session.scalars(
                    select(Run).where(Run.project_id == project_id).order_by(Run.created_at.desc())
                ).first()
                if run is not None:
                    row = session.get(ReportRow, run.id)
                    if row is not None and isinstance(row.report, dict):
                        report = dict(row.report)
            persona = load_persona(session)
            topic = str(brief.get("topic") or "")
            kb_context = top_chunks_for_topic(session, topic, k=6)
            hints = _performance_hints(session)
        if not report:
            report = {
                "summary": str(brief.get("topic") or "untitled"),
                "key_facts": [],
                "misconceptions": [],
                "analogies": [],
                "code_examples": [],
                "numbers_and_stats": [],
                "open_gaps": [],
            }
        if not persona:
            persona = load_persona(session)
        brief.setdefault("topic", "untitled topic")
        brief.setdefault("audience", "intermediate")
        brief.setdefault("angle", "mental model")
        brief.setdefault("target_seconds", 45)
        return {
            "brief": brief,
            "report": report,
            "persona": persona,
            "kb_context": kb_context,
            "sources": sources,
            "performance_hints": hints,
            "drafts": dict(state.get("drafts") or {}),
            "attempts": dict(state.get("attempts") or {}),
            "critiques": dict(state.get("critiques") or {}),
        }

    return context


def _performance_hints(session: Session) -> list[str]:
    try:
        from kural.analytics.memory import performance_hints  # type: ignore[import-not-found]

        hints = performance_hints(session)
        if isinstance(hints, list):
            return [str(item) for item in hints]
    except Exception:
        return []
    return []
