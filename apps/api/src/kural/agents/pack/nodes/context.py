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
        perf_hints = dict(state.get("perf_hints") or {})
        project_id = str(state.get("project_id") or "")
        if session is not None and project_id:
            project = session.get(Project, project_id)
            if project is not None:
                brief = {**dict(project.brief or {}), **brief}
                brief.setdefault("topic", project.title)
                brief.setdefault("audience", "intermediate")
                if not report:
                    # An unscoped legacy regeneration is safe only with a single source run.
                    runs = session.scalars(select(Run).where(Run.project_id == project_id)
                                           .limit(2)).all()
                    row = session.get(ReportRow, runs[0].id) if len(runs) == 1 else None
                    if row is None or not row.report.get("summary"):
                        raise RuntimeError("Select a completed research run before drafting.")
                    report = dict(row.report)
            persona = load_persona(session)
            topic = str(brief.get("topic") or "")
            kb_context = top_chunks_for_topic(session, topic, k=6, project_id=project_id)
            hints, perf_hints = _performance_hints(session)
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
            "perf_hints": perf_hints,
            "drafts": dict(state.get("drafts") or {}),
            "attempts": dict(state.get("attempts") or {}),
            "critiques": dict(state.get("critiques") or {}),
        }

    return context


def _performance_hints(session: Session) -> tuple[list[str], dict[str, Any]]:
    try:
        from kural.analytics.memory import performance_hints

        hints = performance_hints(session)
        payload = hints.model_dump() if hasattr(hints, "model_dump") else {}
        lines: list[str] = []
        if payload.get("top_hook_types"):
            lines.append("top hooks: " + ", ".join(str(item) for item in payload["top_hook_types"]))
        if payload.get("avoid"):
            lines.append("avoid: " + ", ".join(str(item) for item in payload["avoid"]))
        return lines, payload if isinstance(payload, dict) else {}
    except Exception:
        return [], {}
