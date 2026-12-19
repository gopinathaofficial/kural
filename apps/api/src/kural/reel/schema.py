"""Reel document contract. Scene ``type`` values match the renderer pattern registry."""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, BeforeValidator, Field, model_validator

# Names registered in apps/renderer/src/template/icons.tsx.
ICON_NAMES: tuple[str, ...] = (
    "spotify",
    "vscode",
    "chrome",
    "apple",
    "linux",
    "windows",
    "note",
    "download",
    "scroll",
    "cpu",
    "bug",
    "bolt",
    "check",
    "x",
    "shield",
    "code",
    "terminal",
    "database",
    "server",
    "lock",
    "globe",
    "layers",
    "cloud",
    "box",
    "alert",
    "arrow",
    "plus",
)
ICON_SET = frozenset(ICON_NAMES)

PATTERN_TYPES: tuple[str, ...] = (
    "title",
    "comparison",
    "process",
    "threads",
    "race",
    "isolation",
    "keypoint",
    "bullets",
    "code",
    "cta",
)

PATTERN_PURPOSES: dict[str, str] = {
    "title": "Hook and headline that opens the reel.",
    "comparison": "Two concepts side by side with a VS mark.",
    "process": "Several boxes that belong to one system.",
    "threads": "One process containing several threads.",
    "race": "Two actors collide on shared data and produce a bug.",
    "isolation": "One item crashes while another keeps going.",
    "keypoint": "A single big takeaway.",
    "bullets": "A short titled list.",
    "code": "A code editor card with an optional highlighted line.",
    "cta": "Follow prompt that closes the reel.",
}

AccentName = Literal["primary", "blue", "amber", "green", "red", "muted", "ink"]
IconLiteral = Literal[
    "spotify",
    "vscode",
    "chrome",
    "apple",
    "linux",
    "windows",
    "note",
    "download",
    "scroll",
    "cpu",
    "bug",
    "bolt",
    "check",
    "x",
    "shield",
    "code",
    "terminal",
    "database",
    "server",
    "lock",
    "globe",
    "layers",
    "cloud",
    "box",
    "alert",
    "arrow",
    "plus",
]


def _coerce_icon(value: object) -> object:
    if isinstance(value, str) and value not in ICON_SET:
        return "box"
    return value


def _coerce_optional_icon(value: object) -> object:
    if value is None or value == "":
        return None
    return _coerce_icon(value)


def _coerce_accent(value: object) -> object:
    allowed = {"primary", "blue", "amber", "green", "red", "muted", "ink"}
    if isinstance(value, str) and value not in allowed:
        return "primary"
    return value


IconName = Annotated[IconLiteral, BeforeValidator(_coerce_icon)]
OptionalIcon = Annotated[IconLiteral | None, BeforeValidator(_coerce_optional_icon)]
Accent = Annotated[AccentName, BeforeValidator(_coerce_accent)]


class ReelMeta(BaseModel):
    slug: str
    brand: str
    handle: str
    category: str
    title: str
    hashtags: list[str]
    voice: str = "af_heart"
    speed: float = 1.1


class Chip(BaseModel):
    icon: IconName
    label: str


class IconLabel(BaseModel):
    icon: IconName
    label: str


class AccentApp(BaseModel):
    icon: IconName
    label: str
    accent: Accent | None = None


class ComparisonRow(BaseModel):
    icon: IconName
    label: str


class ComparisonSide(BaseModel):
    title: str
    sub: str | None = None
    accent: Accent | None = None
    rows: list[ComparisonRow] = Field(default_factory=list)
    note: str | None = None


class ThreadChip(BaseModel):
    label: str
    icon: OptionalIcon = None


class BulletItem(BaseModel):
    label: str
    text: str
    icon: OptionalIcon = None


class SceneBase(BaseModel):
    id: str
    narration: str
    caption: str | None = None


class TitleScene(SceneBase):
    type: Literal["title"] = "title"
    eyebrow: str = ""
    headline: str
    sub: str = ""
    hint: str | None = None
    chips: list[Chip] = Field(default_factory=list)


class ComparisonScene(SceneBase):
    type: Literal["comparison"] = "comparison"
    left: ComparisonSide
    right: ComparisonSide
    vs: str = "VS"


class ProcessScene(SceneBase):
    type: Literal["process"] = "process"
    apps: list[AccentApp] = Field(min_length=1)
    osLabel: str = "Operating System"


class ThreadsScene(SceneBase):
    type: Literal["threads"] = "threads"
    process: IconLabel
    threads: list[IconLabel] = Field(min_length=1)
    shared: str = "shared memory"
    accent: Accent | None = None
    chips: list[ThreadChip] = Field(default_factory=list)


class RaceScene(SceneBase):
    type: Literal["race"] = "race"
    data: str = "count = 5"
    left: str = "Thread A"
    right: str = "Thread B"


class IsolationScene(SceneBase):
    type: Literal["isolation"] = "isolation"
    crash: IconLabel
    keep: IconLabel


class KeyPointScene(SceneBase):
    type: Literal["keypoint"] = "keypoint"
    eyebrow: str = "KEY TAKEAWAY"
    term: str
    definition: str
    accent: Accent | None = None


class BulletsScene(SceneBase):
    type: Literal["bullets"] = "bullets"
    title: str
    items: list[BulletItem] = Field(min_length=1)


class CodeScene(SceneBase):
    type: Literal["code"] = "code"
    lang: str = "text"
    file: str | None = None
    lines: list[str] = Field(min_length=1)
    highlight: int | None = None


class CtaScene(SceneBase):
    type: Literal["cta"] = "cta"
    kicker: str = "ONE MORE THING"
    line1: str
    line2: str
    follow: str = "Follow"


Scene = Annotated[
    TitleScene
    | ComparisonScene
    | ProcessScene
    | ThreadsScene
    | RaceScene
    | IsolationScene
    | KeyPointScene
    | BulletsScene
    | CodeScene
    | CtaScene,
    Field(discriminator="type"),
]


class ReelDoc(BaseModel):
    meta: ReelMeta
    scenes: list[Scene] = Field(min_length=5, max_length=10)

    @model_validator(mode="after")
    def _scene_rules(self) -> ReelDoc:
        ids = [scene.id for scene in self.scenes]
        if len(ids) != len(set(ids)):
            raise ValueError("scene ids must be unique")
        if self.scenes[0].type != "title":
            raise ValueError("first scene must be title")
        if self.scenes[-1].type != "cta":
            raise ValueError("last scene must be cta")
        return self


WORDS_PER_SECOND = 2.6


def narration_word_count(doc: ReelDoc) -> int:
    return sum(len(scene.narration.split()) for scene in doc.scenes)


def word_budget_bounds(target_seconds: int) -> tuple[float, float, float]:
    target = target_seconds * WORDS_PER_SECOND
    return target, target * 0.9, target * 1.1


def within_word_budget(doc: ReelDoc, target_seconds: int) -> bool:
    _target, low, high = word_budget_bounds(target_seconds)
    words = narration_word_count(doc)
    return low <= words <= high
