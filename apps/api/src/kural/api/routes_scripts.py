"""Script edit, scene regenerate, and re-render."""

from __future__ import annotations

import json
import uuid
from typing import Any

from fastapi import APIRouter, HTTPException
from langchain_core.messages import HumanMessage
from pydantic import BaseModel, ConfigDict, ValidationError

from kural.api.contracts import ScriptOut
from kural.api.serialize import render_payload, script_payload
from kural.db.models import RenderRow, Run, ScriptRow
from kural.db.session import session_scope
from kural.llm.client import structured
from kural.llm.runtime import llm_pair
from kural.queue import notify_work
from kural.reel.schema import ReelDoc

router = APIRouter(tags=["scripts"])


class RegenBody(BaseModel):
    instruction: str = ""


@router.put("/scripts/{script_id}", response_model=ScriptOut)
def save_script(script_id: str, doc: dict[str, Any]) -> dict[str, Any]:
    try:
        parsed = ReelDoc.model_validate(doc)
    except ValidationError as exc:
        raise HTTPException(400, str(exc)) from exc
    with session_scope() as session:
        row = session.get(ScriptRow, script_id)
        if row is None:
            raise HTTPException(404, "script not found")
        row.reel_doc = parsed.model_dump()
        row.version = int(row.version or 1) + 1
        row.approved = False
        row.reviewed_version = None
        row.approved = False
        row.reviewed_version = None
        session.add(row)
        session.flush()
        return script_payload(row)


@router.post("/scripts/{script_id}/scenes/{scene_id}/regenerate")
def regenerate_scene(script_id: str, scene_id: str, body: RegenBody) -> dict[str, Any]:
    with session_scope() as session:
        row = session.get(ScriptRow, script_id)
        if row is None:
            raise HTTPException(404, "script not found")
        reel = dict(row.reel_doc or {})
        raw_scenes = reel.get("scenes") or []
        scenes = [dict(scene) for scene in raw_scenes] if isinstance(raw_scenes, list) else []
        index = next((i for i, scene in enumerate(scenes) if scene.get("id") == scene_id), None)
        if index is None:
            raise HTTPException(404, "scene not found")
        current = dict(scenes[index])
        chat, _reasoner = llm_pair()
        prompt = (
            "Rewrite this reel scene as JSON with the same id and type. "
            f"Instruction: {body.instruction or 'Improve clarity.'}\n"
            f"Scene: {json.dumps(current)}"
        )
        try:
            updated = structured(
                chat, _SceneOut, [HumanMessage(content=prompt)], node="scene_regen"
            )
            merged = {**current, **updated.model_dump(exclude_none=True)}
        except Exception:
            narration = str(current.get("narration") or "")
            merged = {**current, "narration": f"{narration} {body.instruction}".strip()}
        scenes[index] = merged
        reel["scenes"] = scenes
        try:
            parsed = ReelDoc.model_validate(reel)
        except ValidationError as exc:
            raise HTTPException(400, str(exc)) from exc
        row.reel_doc = parsed.model_dump()
        row.version = int(row.version or 1) + 1
        session.add(row)
        session.flush()
        return script_payload(row)


class _SceneOut(BaseModel):
    id: str | None = None
    type: str | None = None
    narration: str | None = None
    caption: str | None = None

    model_config = ConfigDict(extra="allow")


@router.post("/scripts/{script_id}/render")
async def render_script(script_id: str) -> dict[str, Any]:
    with session_scope() as session:
        script = session.get(ScriptRow, script_id, with_for_update=True)
        if script is None:
            raise HTTPException(404, "script not found")
        run = session.get(Run, script.run_id)
        if run is None:
            raise HTTPException(404, "run not found")
        if not script.approved or script.reviewed_version != script.version:
            raise HTTPException(409, "Approve the current script before rendering.")
        if run.status in {"rendering", "qa"}:
            raise HTTPException(409, "A render is already in progress.")
        render_id = uuid.uuid4().hex[:12]
        session.add(RenderRow(id=render_id, script_id=script.id, status="queued", progress=0.0,
                              reviewed_version=script.version))
        run.status = "rendering"
        session.add(run)
    await notify_work(render_id, "render_script", script_id, render_id)
    return {"render_id": render_id, "status": "queued"}


@router.get("/renders/{render_id}")
def get_render(render_id: str) -> dict[str, Any]:
    with session_scope() as session:
        row = session.get(RenderRow, render_id)
        if row is None:
            raise HTTPException(404, "render not found")
        return render_payload(row)
