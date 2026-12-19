"""EDL and clip-candidate contracts for the auto-editor."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


class Word(BaseModel):
    w: str
    start: float
    end: float
    removed: bool = False
    reason: Literal["silence", "filler", "retake", "user"] | None = None


class Overlay(BaseModel):
    kind: Literal["pattern", "broll", "lower_third", "text"]
    start: float
    end: float
    scene: dict[str, Any] | None = None
    media_id: str | None = None
    text: str | None = None


class Segment(BaseModel):
    src_in: float
    src_out: float
    zoom: float = 1.0
    crop: Literal["auto", "center", "none"] = "auto"
    overlays: list[Overlay] = Field(default_factory=list)


class Edl(BaseModel):
    media_id: str
    output: Literal["9x16", "16x9", "1x1"] = "9x16"
    words: list[Word]
    segments: list[Segment]
    captions: bool = True
    caption_style: str | None = None
    intro: bool = True
    outro: bool = True
    music: str | None = None
    punch_ins: bool = True


class CropKey(BaseModel):
    t: float
    cx: float
    cy: float
    scale: float


class ClipCandidate(BaseModel):
    start: float
    end: float
    title: str
    hook: str
    score: float


class RetakeOut(BaseModel):
    groups: list[list[int]] = Field(default_factory=list)
    emphasis: list[int] = Field(default_factory=list)


class OverlayPlan(BaseModel):
    overlays: list[Overlay] = Field(default_factory=list)


class ClipsOut(BaseModel):
    clips: list[ClipCandidate] = Field(default_factory=list)


class EditSettings(BaseModel):
    output: Literal["9x16", "16x9", "1x1"] = "9x16"
    captions: bool = True
    caption_style: str | None = None
    intro: bool = True
    outro: bool = True
    music: str | None = None
    punch_ins: bool = True
    range_start: float | None = None
    range_end: float | None = None
