"""Studio contracts: formats, capabilities, research evidence, readiness."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from sqlalchemy import select

from kural.api.contracts import CapabilitiesOut, FormatsOut
from kural.assets.schema import FORMAT_REGISTRY
from kural.config import get_settings
from kural.db.models import NoteRow, ReportRow, Run, SourceRow
from kural.db.session import session_scope
from kural.publish.capabilities import CAPABILITIES

router = APIRouter(tags=["studio"])


class ExclusionBody(BaseModel):
    source_id: str
    excluded: bool = True


@router.get("/formats", response_model=FormatsOut)
def list_formats() -> dict[str, Any]:
    return {"formats": FORMAT_REGISTRY}


@router.get("/capabilities", response_model=CapabilitiesOut)
def list_capabilities() -> dict[str, Any]:
    settings = get_settings()
    return {
        "publish_dry_run": settings.publish_dry_run,
        "platforms": CAPABILITIES,
        "gpu_url": settings.gpu_url,
        "cpu_alternatives": ["kokoro", "ffmpeg"],
    }


@router.get("/runs/{run_id}/evidence")
def run_evidence(
    run_id: str, source_id: str | None = None, claim: int | None = None
) -> dict[str, Any]:
    with session_scope() as session:
        run = session.get(Run, run_id)
        if run is None:
            raise HTTPException(404, "run not found")
        sources = list(session.scalars(select(SourceRow).where(SourceRow.run_id == run_id)))
        notes = list(session.scalars(select(NoteRow).where(NoteRow.run_id == run_id)))
        report = session.get(ReportRow, run_id)
        chosen = None
        if source_id:
            chosen = next(
                (row for row in sources if row.id == source_id or row.id.endswith(f":{source_id}")),
                None,
            )
            if chosen is None:
                raise HTTPException(404, "Unknown source. Needs check.")
        facts = []
        if report and isinstance(report.report, dict):
            raw_facts = report.report.get("key_facts") or []
            facts = list(raw_facts) if isinstance(raw_facts, list) else []
        selected_claim = facts[claim] if claim is not None and 0 <= claim < len(facts) else None
        excerpt = None
        if chosen is not None:
            excerpt = chosen.excerpt
            if selected_claim:
                ids = selected_claim.get("source_ids") or []
                short = chosen.id.split(":", 1)[-1]
                if short not in ids and chosen.id not in ids:
                    excerpt = None
        return {
            "run_id": run_id,
            "project_id": run.project_id,
            "source": None if chosen is None else {
                "id": chosen.id.split(":", 1)[-1],
                "url": chosen.url,
                "title": chosen.title,
                "excerpt": chosen.excerpt,
                "status": chosen.status,
                "retrieved_at": chosen.retrieved_at.isoformat() if chosen.retrieved_at else None,
            },
            "claim": selected_claim,
            "excerpt": excerpt if chosen is not None else None,
            "needs_check": bool(selected_claim) and not excerpt,
            "sources": [
                {
                    "id": row.id.split(":", 1)[-1],
                    "status": row.status,
                    "url": row.url,
                    "excerpt": row.excerpt,
                }
                for row in sources
            ],
            "notes": [
                {"claim": note.claim, "evidence": note.evidence, "source_id": note.source_id}
                for note in notes
            ],
        }


@router.post("/runs/{run_id}/exclusions")
def exclude_source(run_id: str, body: ExclusionBody) -> dict[str, Any]:
    with session_scope() as session:
        run = session.get(Run, run_id)
        if run is None:
            raise HTTPException(404, "run not found")
        brief = dict(run.brief or {})
        raw_excluded = brief.get("excluded_source_ids") or []
        excluded = list(raw_excluded) if isinstance(raw_excluded, list) else []
        if body.excluded and body.source_id not in excluded:
            excluded.append(body.source_id)
        if not body.excluded:
            excluded = [item for item in excluded if item != body.source_id]
        brief["excluded_source_ids"] = excluded
        brief["changed"] = True
        run.brief = brief
        session.add(run)
        return {"run_id": run_id, "excluded_source_ids": excluded, "brief_changed": True}


@router.get("/runs/{run_id}/compare/{other_id}")
def compare_runs(run_id: str, other_id: str) -> dict[str, Any]:
    with session_scope() as session:
        left = session.get(ReportRow, run_id)
        right = session.get(ReportRow, other_id)
        if left is None or right is None:
            raise HTTPException(404, "report not found")
        return {"left": left.report, "right": right.report}
