"""Script subgraph state and structured LLM outputs."""

from __future__ import annotations

import operator
from typing import Annotated, Any, Literal, TypedDict

from pydantic import BaseModel, Field, field_validator, model_validator


class Hook(BaseModel):
    style: Literal[
        "curiosity_gap",
        "contrarian",
        "interview_question",
        "youre_doing_it_wrong",
        "stat",
    ]
    text: str


class HookList(BaseModel):
    hooks: list[Hook] = Field(min_length=5, max_length=5)


class HookScore(BaseModel):
    index: int
    score: float
    reason: str = ""


class HookScores(BaseModel):
    scores: list[HookScore]


class Beat(BaseModel):
    role: Literal["hook", "problem", "explanation", "example", "gotcha", "takeaway", "cta"]
    narration: str
    caption: str | None = None


class ScriptDraft(BaseModel):
    beats: list[Beat] = Field(min_length=5, max_length=10)


class CriticScores(BaseModel):
    hook_strength: int = Field(ge=0, le=10)
    technical_accuracy: int = Field(ge=0, le=10)
    clarity: int = Field(ge=0, le=10)
    pacing: int = Field(ge=0, le=10)
    visual_variety: int = Field(ge=0, le=10)
    cta: int = Field(ge=0, le=10)
    notes: str = ""

    def values(self) -> list[int]:
        return [
            self.hook_strength,
            self.technical_accuracy,
            self.clarity,
            self.pacing,
            self.visual_variety,
            self.cta,
        ]

    @property
    def average(self) -> float:
        vals = self.values()
        return sum(vals) / len(vals)

    def failed(self) -> bool:
        return any(value < 7 for value in self.values()) or self.average < 8


class YoutubeCaptions(BaseModel):
    title: str = Field(max_length=100)
    description: str

    @field_validator("title")
    @classmethod
    def _shorts_tag(cls, value: str) -> str:
        if "#shorts" not in value.lower():
            raise ValueError("YouTube title must include #shorts")
        return value


class InstagramCaptions(BaseModel):
    caption: str = Field(max_length=2200)
    hashtags: list[str] = Field(min_length=5, max_length=15)


class Captions(BaseModel):
    youtube: YoutubeCaptions
    instagram: InstagramCaptions

    @model_validator(mode="after")
    def _hashtag_shape(self) -> Captions:
        for tag in self.instagram.hashtags:
            if not tag.startswith("#"):
                raise ValueError("Instagram hashtags must start with #")
        return self


class ScriptState(TypedDict, total=False):
    report: dict[str, Any]
    brief: dict[str, Any]
    sources: list[dict[str, Any]]
    hooks: list[dict[str, Any]]
    chosen_hook: dict[str, Any]
    beats: list[dict[str, Any]]
    reel: dict[str, Any]
    validate_errors: list[str]
    validate_attempts: int
    reel_valid: bool
    critic: dict[str, Any]
    critic_rounds: int
    revision_notes: str
    revise: bool
    needs_review: bool
    captions: dict[str, Any]
    visited: Annotated[list[str], operator.add]
