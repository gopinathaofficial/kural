"""JSON shapes expected by the web UI."""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from kural.db.models import PostRow, RenderRow, Run, ScriptRow, SourceRow
from kural.db.repo import (
    llm_summary,
    posts_for_run,
    renders_for_run,
    report_for,
    run_cost,
    scripts_for,
    sources_for,
)


def run_summary(session: Session, run: Run) -> dict[str, Any]:
    renders = renders_for_run(session, run.id)
    thumb = next((row.thumb_path for row in reversed(renders) if row.thumb_path), None)
    return {
        "id": run.id,
        "run_id": run.id,
        "project_id": run.project_id,
        "topic": run.topic,
        "status": run.status,
        "cost_usd": run.cost_usd if run.cost_usd else run_cost(session, run.id),
        "created_at": run.created_at.isoformat() if run.created_at else None,
        "thumb_url": thumb,
        "error": run.error,
    }


def run_detail(session: Session, run: Run) -> dict[str, Any]:
    brief = dict(run.brief or {})
    payload = run_summary(session, run)
    payload.update(
        {
            "brief": {
                "topic": brief.get("topic") or run.topic,
                "audience": brief.get("audience"),
                "angle": brief.get("angle"),
                "target_seconds": brief.get("target_seconds"),
                "auto_approve": False,
            },
            "report": report_for(session, run.id),
            "sources": [_source(row) for row in sources_for(session, run.id)],
            "scripts": [_script(row) for row in scripts_for(session, run.id)],
            "renders": [_render(row) for row in renders_for_run(session, run.id)],
            "posts": [_post(row) for row in posts_for_run(session, run.id)],
            "cost": llm_summary(session, run.id),
        }
    )
    return payload


def _source(row: SourceRow) -> dict[str, Any]:
    source_id = row.id.split(":", 1)[-1]
    return {
        "id": source_id,
        "url": row.url,
        "title": row.title,
        "domain": row.domain,
        "score": row.score,
        "excerpt": row.excerpt,
        "source_type": getattr(row, "source_type", None) or "web",
        "engagement": getattr(row, "engagement", None) or {},
        "status": getattr(row, "status", None) or "success",
        "retrieved_at": row.retrieved_at.isoformat() if row.retrieved_at else None,
    }


def script_payload(row: ScriptRow) -> dict[str, Any]:
    return _script(row)


def _script(row: ScriptRow) -> dict[str, Any]:
    critic = dict(row.critic or {})
    scores = critic.get("scores")
    if not isinstance(scores, list):
        scores = [
            {"name": key, "score": value}
            for key, value in critic.items()
            if isinstance(value, (int, float)) and key != "average"
        ]
    average = critic.get("average")
    if average is None and scores:
        average = sum(float(item["score"]) for item in scores) / len(scores)
    notes = critic.get("notes")
    if isinstance(notes, str):
        notes_list = [notes] if notes else []
    elif isinstance(notes, list):
        notes_list = [str(item) for item in notes]
    else:
        notes_list = []
    return {
        "id": row.id,
        "version": row.version,
        "reel_doc": row.reel_doc,
        "critic": {
            "average": average,
            "scores": scores,
            "notes": notes_list,
            **{k: v for k, v in critic.items() if k not in {"average", "scores", "notes"}},
        },
        "captions": row.captions or {},
        "approved": row.approved and row.reviewed_version == row.version,
    }


def render_payload(row: RenderRow) -> dict[str, Any]:
    return _render(row)


def _render(row: RenderRow) -> dict[str, Any]:
    return {
        "id": row.id,
        "script_id": row.script_id,
        "status": row.status,
        "progress": row.progress,
        "mp4_path": row.mp4_path,
        "thumb_path": row.thumb_path,
        "qa": row.qa,
    }


def post_payload(row: PostRow) -> dict[str, Any]:
    return _post(row)


def _post(row: PostRow) -> dict[str, Any]:
    return {
        "id": row.id,
        "platform": row.platform,
        "status": row.status,
        "url": row.url,
        "scheduled_at": row.scheduled_at.isoformat() if row.scheduled_at else None,
        "error": row.error,
    }
