"""Reel document contract. Scene ``type`` values match the renderer pattern registry."""

from __future__ import annotations

from typing import Annotated, Any, Literal

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, ValidationError, model_validator

# Names registered in packages/templates/src/icons.tsx.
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
    "diagram",
    "steps",
    "stat",
    "table",
    "quiz",
    "terminal",
    "complexity",
    "codeDiff",
    "metaphor",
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
    "diagram": "Nodes and edges with animated arrows, for system design.",
    "steps": "A numbered flow of steps.",
    "stat": "One big number with a label.",
    "table": "A 2-4 column comparison table.",
    "quiz": "A question plus a reveal, such as what's the output.",
    "terminal": "Typed shell commands and output.",
    "complexity": "A Big-O curve chart with one highlight.",
    "codeDiff": "Before and after code panes.",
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
    brand: str | dict[str, Any]
    handle: str
    category: str
    title: str
    hashtags: list[str]
    voice: str = "am_michael"
    speed: float = 1.1
    theme: Literal["light", "dark"] = "light"
    hook: str | None = None
    thumbHook: str | None = None
    brandVersion: int | None = None
    audioMode: Literal["tts", "prebuilt"] | None = None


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


EmotionName = Literal["neutral", "excited", "curious", "serious", "playful", "emphatic"]


class SceneBase(BaseModel):
    id: str
    narration: str
    caption: str | None = None
    emotion: EmotionName | None = None
    tail_s: float = 0.5
    duration: float | None = None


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


class DiagramNode(BaseModel):
    id: str
    label: str
    icon: OptionalIcon = None


class DiagramEdge(BaseModel):
    from_: str = Field(alias="from")
    to: str
    label: str | None = None

    model_config = ConfigDict(populate_by_name=True)


class DiagramScene(SceneBase):
    type: Literal["diagram"] = "diagram"
    title: str = ""
    nodes: list[DiagramNode] = Field(min_length=1)
    edges: list[DiagramEdge] = Field(default_factory=list)


class StepItem(BaseModel):
    label: str
    text: str | None = None


class StepsScene(SceneBase):
    type: Literal["steps"] = "steps"
    title: str = ""
    steps: list[StepItem] = Field(min_length=1)


class StatScene(SceneBase):
    type: Literal["stat"] = "stat"
    value: str
    label: str
    delta: str | None = None


class TableScene(SceneBase):
    type: Literal["table"] = "table"
    title: str = ""
    columns: list[str] = Field(min_length=2, max_length=4)
    rows: list[list[str]] = Field(min_length=1)


class QuizScene(SceneBase):
    type: Literal["quiz"] = "quiz"
    prompt: str
    code: str = ""
    choices: list[str] = Field(default_factory=list)
    answer: int = 0
    reveal: str = ""


class TerminalLine(BaseModel):
    text: str
    prompt: str | None = None


class TerminalScene(SceneBase):
    type: Literal["terminal"] = "terminal"
    title: str = "bash"
    lines: list[TerminalLine] = Field(min_length=1)


class ComplexityScene(SceneBase):
    type: Literal["complexity"] = "complexity"
    title: str = ""
    highlight: str = "O(1)"
    curves: list[str] = Field(default_factory=lambda: ["O(1)", "O(log n)", "O(n)", "O(n²)"])


class CodeDiffSide(BaseModel):
    label: str | None = None
    lines: list[str] = Field(min_length=1)


class CodeDiffScene(SceneBase):
    type: Literal["codeDiff"] = "codeDiff"
    before: CodeDiffSide
    after: CodeDiffSide


class MetaphorScene(SceneBase):
    type: Literal["metaphor"] = "metaphor"
    title: str = ""
    elements: list[dict[str, Any]] = Field(min_length=1)
    moves: list[dict[str, Any]] = Field(default_factory=list)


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
    | CtaScene
    | DiagramScene
    | StepsScene
    | StatScene
    | TableScene
    | QuizScene
    | TerminalScene
    | ComplexityScene
    | CodeDiffScene
    | MetaphorScene,
    Field(discriminator="type"),
]


class ReelDoc(BaseModel):
    meta: ReelMeta
    scenes: list[Scene] = Field(min_length=5, max_length=10)
    wordTimings: dict[str, object] | None = None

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


def reel_validation_message(doc: object, exc: ValidationError) -> str:
    scenes = doc.get("scenes") if isinstance(doc, dict) else None
    parts: list[str] = []
    for err in exc.errors():
        loc = tuple(err.get("loc") or ())
        msg = str(err.get("msg") or "invalid")
        if loc and loc[0] == "scenes" and len(loc) >= 2 and isinstance(loc[1], int):
            index = loc[1]
            scene: dict[str, Any] = {}
            if isinstance(scenes, list) and 0 <= index < len(scenes) and isinstance(scenes[index], dict):
                scene = scenes[index]
            scene_type = str(scene.get("type") or "")
            rest = [str(item) for item in loc[2:] if str(item) != scene_type]
            label = f"Scene {index + 1}"
            if scene.get("id"):
                label += f" ({scene['id']})"
            if scene_type:
                label += f" {scene_type}"
            if rest and err.get("type") == "missing":
                parts.append(f"{label} is missing {'.'.join(rest)}")
            elif rest:
                parts.append(f"{label} {'.'.join(rest)}: {msg}")
            else:
                parts.append(f"{label}: {msg}")
        else:
            path = ".".join(str(item) for item in loc) or "reel"
            parts.append(f"{path}: {msg}")
    if not parts:
        parts.append(str(exc))
    return "This reel is incomplete: " + "; ".join(parts)


def require_valid_reel(doc: object) -> ReelDoc:
    if not isinstance(doc, dict):
        raise ValueError("This reel is incomplete: reel document must be an object")
    try:
        return ReelDoc.model_validate(doc)
    except ValidationError as exc:
        raise ValueError(reel_validation_message(doc, exc)) from exc
