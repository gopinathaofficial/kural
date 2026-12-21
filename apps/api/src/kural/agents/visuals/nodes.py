# ruff: noqa: E501
"""Visual director nodes."""

from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any

from langchain_core.messages import HumanMessage
from pydantic import ValidationError

from kural.agents.visuals.heuristics import (
    enforce_budget,
    heuristic_beat,
    heuristic_visual,
)
from kural.agents.visuals.prompts import render_prompt
from kural.agents.visuals.schemas import (
    BeatAnalysis,
    SceneBeat,
    ShotPlan,
    VisualBudget,
    VisualState,
)
from kural.llm.budget import BudgetExceeded
from kural.llm.client import StructuredOutputError, structured
from kural.reel.schema import ReelDoc, SceneVisual
from kural.visuals.assets.lottie import icon_ids

KITS = ["terrain", "network", "field", "corridor", "stack", "orbit"]
LOOKS = ["none", "film", "sepia", "cool", "dusk"]
MOVES = ["pushIn", "pullOut", "dollyZoom", "orbit", "crane", "pan", "shake", "rackFocus"]
TRANSITIONS = ["lightLeak", "flash", "whip", "filmBurn", "none"]
INFO_DENSE = {"code", "codeDiff", "table", "terminal", "diagram", "quiz", "complexity", "comparison"}


def _scenes(state: VisualState) -> list[dict[str, Any]]:
    reel = state.get("reel") or {}
    return [s for s in reel.get("scenes", []) if isinstance(s, dict)]


def make_beat_analyzer(chat: Any) -> Callable[[VisualState], dict[str, Any]]:
    def beat_analyzer(state: VisualState) -> dict[str, Any]:
        scenes = _scenes(state)
        prompt = render_prompt(
            "beats.j2",
            scenes=[{"id": s.get("id"), "type": s.get("type"), "narration": s.get("narration")} for s in scenes],
        )
        try:
            analysis = structured(chat, BeatAnalysis, [HumanMessage(content=prompt)], node="beat_analyzer")
            by_id = {b.scene_id: b for b in analysis.scenes}
        except (BudgetExceeded, StructuredOutputError, ValidationError):
            by_id = {}
        merged = {str(s.get("id")): by_id.get(str(s.get("id"))) or heuristic_beat(s) for s in scenes}
        return {
            "analysis": {sid: beat.model_dump() for sid, beat in merged.items()},
            "visited": ["beat_analyzer"],
        }

    return beat_analyzer


def make_shot_planner(chat: Any, budget: VisualBudget) -> Callable[[VisualState], dict[str, Any]]:
    def shot_planner(state: VisualState) -> dict[str, Any]:
        scenes = _scenes(state)
        analysis = state.get("analysis") or {}
        prompt = render_prompt(
            "shots.j2",
            scenes=[{"id": s.get("id"), "type": s.get("type"), "narration": s.get("narration")} for s in scenes],
            analysis={sid: json.dumps(a) for sid, a in analysis.items()},
            kits=KITS,
            icons=icon_ids(),
            grade_looks=LOOKS,
            moves=MOVES,
            transitions=TRANSITIONS,
            budget=budget,
            validate_errors="\n".join(state.get("validate_errors") or []) or "(none)",
            avoid=json.dumps(state.get("avoid") or {}),
        )
        planned: dict[str, dict[str, Any]] = {}
        try:
            plan = structured(chat, ShotPlan, [HumanMessage(content=prompt)], node="shot_planner")
            planned = {shot.scene_id: shot.visual.model_dump(exclude_none=True) for shot in plan.shots}
        except (BudgetExceeded, StructuredOutputError, ValidationError):
            planned = {}
        shots: list[dict[str, Any]] = []
        for index, scene in enumerate(scenes):
            sid = str(scene.get("id"))
            if scene.get("type") == "metaphor":
                # Metaphor scenes are hand-edited; the director never touches them.
                shots.append({"scene_id": sid, "visual": {}, "source": "skip"})
            elif sid in planned:
                shots.append({"scene_id": sid, "visual": planned[sid], "source": "llm"})
            else:
                beat = SceneBeat.model_validate(analysis.get(sid) or {"scene_id": sid})
                visual = heuristic_visual(
                    index, len(scenes), scene, beat, int(state.get("variant") or 0)
                )
                shots.append({"scene_id": sid, "visual": visual.model_dump(exclude_none=True), "source": "rules"})
        return {"shots": shots, "visited": ["shot_planner"]}

    return shot_planner


def make_asset_resolver(budget: VisualBudget) -> Callable[[VisualState], dict[str, Any]]:
    """Turn intents into concrete, cacheable queries. Never lets the model invent file paths."""

    def asset_resolver(state: VisualState) -> dict[str, Any]:
        scenes = {str(s.get("id")): s for s in _scenes(state)}
        visuals: dict[str, SceneVisual] = {}
        shots = list(state.get("shots") or [])
        for shot in shots:
            try:
                visuals[shot["scene_id"]] = SceneVisual.model_validate(shot["visual"])
            except ValidationError:
                visuals[shot["scene_id"]] = SceneVisual()
        for sid, visual in visuals.items():
            kind = str(scenes.get(sid, {}).get("type"))
            if visual.overlay == "hero" and visual.hero is None and kind in INFO_DENSE:
                visual.overlay = "pattern"  # code, tables and diagrams must stay readable
            if kind == "cta":
                visual.overlay = "pattern"
            scene = scenes.get(sid, {})
            for vshot in visual.shots:
                sb = vshot.backdrop
                if sb is None:
                    continue
                sb.src = sb.depth = sb.matte = None
                if sb.kind in {"still", "clip"} or (sb.kind == "archive" and (not sb.query or sb.source == "photo")):
                    sb.kind = "gradient"  # cuts inside a scene stay cheap: archive photos or gradients only
                    sb.treatment = None
                if sb.kind == "archive" and sb.treatment is None:
                    sb.treatment = "kenBurns"
            known = icon_ids()
            visual.motifs = [m for m in visual.motifs if m.kind != "icon" or m.icon in known][:2]
            b = visual.backdrop
            if b is None:
                continue
            b.src = b.depth = b.matte = None  # assets are resolved after approval, never by the model
            if b.kind == "manim" and not b.template:
                b.kind = "gradient"
            if b.kind == "archive" and (not b.query or b.source == "photo"):
                b.kind = "gradient"  # stock photos of places/objects rarely carry meaning; people only
            if b.kind in {"still", "clip"}:
                b.prompt = b.prompt or str(scene.get("narration") or "")[:160]
                b.seed = b.seed if b.seed is not None else abs(hash_text(sid + b.prompt)) % 1_000_000
            if b.kind == "clip":
                b.engine = b.engine or "ltx"
            if b.kind in {"archive", "still", "clip"} and b.treatment is None:
                b.treatment = "kenBurns"
        notes = enforce_budget(visuals, budget)
        out = []
        for shot in shots:
            sid = shot["scene_id"]
            out.append({**shot, "visual": visuals[sid].model_dump(exclude_none=True)})
        cost = {
            "gpu_minutes": round(sum(budget.cost_of(v) for v in visuals.values()), 2),
            "notes": notes,
        }
        return {"shots": out, "cost": cost, "visited": ["asset_resolver"]}

    return asset_resolver


def hash_text(text: str) -> int:
    value = 2166136261
    for ch in text.encode("utf-8"):
        value = ((value ^ ch) * 16777619) & 0xFFFFFFFF
    return value


def make_validate(budget: VisualBudget) -> Callable[[VisualState], dict[str, Any]]:
    def validate(state: VisualState) -> dict[str, Any]:
        attempts = int(state.get("validate_attempts") or 0) + 1
        errors: list[str] = []
        reel = dict(state.get("reel") or {})
        scenes = [dict(s) for s in reel.get("scenes", [])]
        by_id = {str(s.get("id")): s for s in scenes}
        seen: set[str] = set()
        for shot in state.get("shots") or []:
            sid = shot["scene_id"]
            seen.add(sid)
            if sid not in by_id:
                errors.append(f"shot for unknown scene {sid}")
                continue
            if shot.get("source") != "skip":
                by_id[sid]["visual"] = shot["visual"]
        for sid in by_id:
            if sid not in seen:
                errors.append(f"scene {sid} has no shot")
        try:
            doc = ReelDoc.model_validate({**reel, "scenes": scenes})
        except ValidationError as exc:
            for err in exc.errors():
                errors.append(f"{'.'.join(str(p) for p in err['loc'])}: {err['msg']}")
            doc = None
        if doc is not None:
            for scene in doc.scenes:
                v = scene.visual
                if v is None or scene.type == "metaphor":
                    continue
                if not v.camera:
                    errors.append(f"scene {scene.id}: add at least one camera move (the camera never stops)")
            clips = sum(1 for s in doc.scenes if s.visual and s.visual.backdrop and s.visual.backdrop.kind == "clip")
            if clips > budget.max_clips:
                errors.append(f"{clips} clips exceed the limit of {budget.max_clips}")
            reel = doc.model_dump(exclude_none=True)
        return {
            "reel": reel,
            "validate_errors": errors,
            "validate_attempts": attempts,
            "visuals_valid": not errors,
            "visited": ["validate"],
        }

    return validate


def make_preview() -> Callable[[VisualState], dict[str, Any]]:
    """Cheap preview plan: one frame per visual moment, for the contact sheet and QA stills."""

    def preview(state: VisualState) -> dict[str, Any]:
        frames: list[dict[str, Any]] = []
        for scene in (state.get("reel") or {}).get("scenes", []):
            visual = scene.get("visual") or {}
            times: list[Any] = [0.6]
            for item in [*(visual.get("camera") or []), *(visual.get("cues") or [])]:
                if item.get("at") is not None:
                    times.append(item["at"])
            frames.append({"scene_id": scene["id"], "at": times[:4]})
        return {"preview": {"frames": frames}, "visited": ["preview"]}

    return preview
