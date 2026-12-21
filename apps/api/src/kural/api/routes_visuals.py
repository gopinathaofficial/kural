"""Visual director routes: propose a shot list, edit it, then approve it for render.

The shot list lives in each scene's ``visual`` block. Any change resets script approval, so
nothing expensive runs until the user approves the exact version they reviewed.
"""

from __future__ import annotations

import asyncio
import uuid
from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ValidationError

from kural.agents.visuals import run_visuals
from kural.agents.visuals.schemas import VisualBudget
from kural.api.serialize import script_payload
from kural.db.models import RenderRow, Run, ScriptRow
from kural.db.session import session_scope
from kural.llm.runtime import llm_pair
from kural.queue import notify_work
from kural.reel.schema import ReelDoc, SceneVisual, require_valid_reel

router = APIRouter(tags=["visuals"])


class ApproveBody(BaseModel):
    version: int | None = None
    render: bool = False


class RerollBody(BaseModel):
    variant: int = 1


def _shots(reel: dict[str, Any], budget: VisualBudget) -> dict[str, Any]:
    items = []
    gpu = 0.0
    for scene in reel.get("scenes", []):
        raw = scene.get("visual")
        if raw is None:
            items.append({"scene_id": scene["id"], "visual": None, "cost": 0.0, "locked": False})
            continue
        visual = SceneVisual.model_validate(raw)
        cost = budget.cost_of(visual)
        gpu += cost
        items.append({
            "scene_id": scene["id"],
            "type": scene.get("type"),
            "visual": visual.model_dump(exclude_none=True),
            "cost": round(cost, 2),
            "locked": visual.locked,
        })
    return {"shots": items, "gpu_minutes": round(gpu, 2), "budget": budget.model_dump(exclude={"COST"})}


def _save(session: Any, row: ScriptRow, reel: dict[str, Any]) -> None:
    parsed = require_valid_reel(reel)
    row.reel_doc = parsed.model_dump(exclude_none=True)
    row.version = int(row.version or 1) + 1
    row.approved = False
    row.reviewed_version = None
    session.add(row)
    session.flush()


def _row(session: Any, script_id: str) -> ScriptRow:
    row = session.get(ScriptRow, script_id, with_for_update=True)
    if row is None:
        raise HTTPException(404, "script not found")
    return row


@router.get("/scripts/{script_id}/visuals")
def get_visuals(script_id: str) -> dict[str, Any]:
    with session_scope() as session:
        row = session.get(ScriptRow, script_id)
        if row is None:
            raise HTTPException(404, "script not found")
        return {"version": row.version, **_shots(dict(row.reel_doc or {}), VisualBudget())}


@router.post("/scripts/{script_id}/visuals/propose")
async def propose_visuals(script_id: str) -> dict[str, Any]:
    with session_scope() as session:
        row = session.get(ScriptRow, script_id)
        if row is None:
            raise HTTPException(404, "script not found")
        reel = dict(row.reel_doc or {})
    chat, _ = llm_pair()
    out = await asyncio.to_thread(run_visuals, reel, chat=chat)
    if not out.get("visuals_valid"):
        raise HTTPException(422, "; ".join(out.get("validate_errors") or ["invalid shot list"]))
    proposed = out["reel"]
    with session_scope() as session:
        row = _row(session, script_id)
        # Locked shots survive a new proposal.
        old = {s["id"]: s.get("visual") for s in (row.reel_doc or {}).get("scenes", [])}
        for scene in proposed["scenes"]:
            prior = old.get(scene["id"])
            if prior and prior.get("locked"):
                scene["visual"] = prior
        _save(session, row, proposed)
        return {
            "script": script_payload(row), "version": row.version,
            **_shots(row.reel_doc, VisualBudget()), "cost": out.get("cost"),
            "preview": out.get("preview"),
        }


@router.put("/scripts/{script_id}/scenes/{scene_id}/visual")
def set_visual(script_id: str, scene_id: str, body: dict[str, Any] | None = None) -> dict[str, Any]:
    """Swap, edit, lock or clear (null body) one scene's shot."""
    if body is not None:
        try:
            SceneVisual.model_validate(body)
        except ValidationError as exc:
            raise HTTPException(400, str(exc)) from exc
    with session_scope() as session:
        row = _row(session, script_id)
        reel = dict(row.reel_doc or {})
        scenes = [dict(s) for s in reel.get("scenes", [])]
        scene = next((s for s in scenes if s.get("id") == scene_id), None)
        if scene is None:
            raise HTTPException(404, "scene not found")
        if body is None:
            scene.pop("visual", None)
        else:
            scene["visual"] = body
        reel["scenes"] = scenes
        try:
            _save(session, row, reel)
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from exc
        return {"script": script_payload(row), "version": row.version, **_shots(row.reel_doc, VisualBudget())}


@router.post("/scripts/{script_id}/scenes/{scene_id}/visual/reroll")
async def reroll_visual(script_id: str, scene_id: str, body: RerollBody | None = None) -> dict[str, Any]:
    with session_scope() as session:
        row = session.get(ScriptRow, script_id)
        if row is None:
            raise HTTPException(404, "script not found")
        reel = dict(row.reel_doc or {})
    scenes = reel.get("scenes", [])
    current = next((s for s in scenes if s.get("id") == scene_id), None)
    if current is None:
        raise HTTPException(404, "scene not found")
    prior = current.get("visual") or {}
    if prior.get("locked"):
        raise HTTPException(409, "This shot is locked. Unlock it to re-roll.")
    chat, _ = llm_pair()
    variant = (body.variant if body else 1)
    out = await asyncio.to_thread(
        run_visuals, reel, chat=chat, variant=variant, avoid={scene_id: prior}
    )
    fresh = next((s for s in out["reel"]["scenes"] if s.get("id") == scene_id), None)
    if fresh is None or "visual" not in fresh:
        raise HTTPException(422, "The director produced no shot for this scene.")
    with session_scope() as session:
        row = _row(session, script_id)
        reel = dict(row.reel_doc or {})
        reel["scenes"] = [
            {**s, "visual": fresh["visual"]} if s.get("id") == scene_id else s
            for s in reel.get("scenes", [])
        ]
        _save(session, row, reel)
        return {"script": script_payload(row), "version": row.version, **_shots(row.reel_doc, VisualBudget())}


@router.post("/scripts/{script_id}/visuals/approve")
async def approve_visuals(script_id: str, body: ApproveBody | None = None) -> dict[str, Any]:
    """Approve the reviewed version. Optionally start the render, which prepares the assets."""
    want = body or ApproveBody()
    render_id: str | None = None
    with session_scope() as session:
        row = _row(session, script_id)
        if want.version is not None and want.version != row.version:
            raise HTTPException(409, "The script changed. Review the current shot list.")
        ReelDoc.model_validate(row.reel_doc)
        row.approved = True
        row.reviewed_version = row.version
        session.add(row)
        if want.render:
            run = session.get(Run, row.run_id)
            if run is None:
                raise HTTPException(404, "run not found")
            if run.status in {"rendering", "qa"}:
                raise HTTPException(409, "A render is already in progress.")
            render_id = uuid.uuid4().hex[:12]
            session.add(RenderRow(id=render_id, script_id=row.id, status="queued", progress=0.0,
                                  reviewed_version=row.version))
            run.status = "rendering"
            session.add(run)
        version = row.version
        totals = _shots(dict(row.reel_doc or {}), VisualBudget())
    if render_id:
        await notify_work(render_id, "render_script", script_id, render_id)
    return {"approved": True, "version": version, "render_id": render_id, **totals}
