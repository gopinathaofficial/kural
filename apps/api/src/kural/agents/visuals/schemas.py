# ruff: noqa: E501
"""Structured outputs and budget rules for the visual director."""

from __future__ import annotations

import operator
from typing import Annotated, Any, Literal, TypedDict

from pydantic import BaseModel, Field

from kural.reel.schema import SceneVisual


class SceneBeat(BaseModel):
    scene_id: str
    people: list[str] = Field(default_factory=list)
    entities: list[str] = Field(default_factory=list)
    concepts: list[str] = Field(default_factory=list)
    actions: list[str] = Field(default_factory=list)
    numbers: list[str] = Field(default_factory=list)
    tone: Literal["calm", "tense", "wonder", "urgent", "playful"] = "calm"


class BeatAnalysis(BaseModel):
    scenes: list[SceneBeat]


class Shot(BaseModel):
    scene_id: str
    visual: SceneVisual
    rationale: str = ""


class ShotPlan(BaseModel):
    shots: list[Shot]


class VisualBudget(BaseModel):
    """Per-reel limits. Costs are rough GPU minutes on an RTX 4070 SUPER class card."""

    max_clips: int = 3
    max_stills: int = 6
    max_gpu_minutes: float = 25.0

    COST: dict[str, float] = Field(default_factory=lambda: {"wan": 6.0, "ltx": 2.0, "still": 0.3, "depth": 0.1, "matte": 0.2})

    def cost_of(self, visual: SceneVisual) -> float:
        b = visual.backdrop
        if b is None:
            return 0.0
        total = 0.0
        if b.kind == "clip":
            total += self.COST.get(b.engine or "ltx", 2.0) + self.COST["still"]
        elif b.kind == "still":
            total += self.COST["still"]
        if b.kind in {"still", "archive", "clip"} and b.treatment == "parallax":
            total += self.COST["depth"]
        if b.treatment == "cutout":
            total += self.COST["matte"]
        return total


class VisualState(TypedDict, total=False):
    reel: dict[str, Any]
    analysis: dict[str, Any]
    shots: list[dict[str, Any]]
    validate_errors: list[str]
    validate_attempts: int
    visuals_valid: bool
    variant: int
    avoid: dict[str, Any]
    preview: dict[str, Any]
    cost: dict[str, Any]
    visited: Annotated[list[str], operator.add]
