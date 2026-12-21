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


GradeLook = Literal["none", "film", "sepia", "cool", "dusk"]
WorldKit = Literal["terrain", "network", "field", "corridor", "stack", "orbit"]
CameraMove = Literal["pushIn", "pullOut", "dollyZoom", "orbit", "crane", "pan", "shake", "rackFocus"]  # noqa: E501
CueName = Literal["eraTicker"]
TransitionKind = Literal["lightLeak", "flash", "whip", "filmBurn", "none"]


class VisualBackdrop(BaseModel):
    kind: Literal["archive", "still", "clip", "manim", "gradient", "none"] = "gradient"
    src: str | None = None
    depth: str | None = None
    matte: str | None = None
    query: str | None = None
    # archive only: "portrait" = the Wikidata main image of a person/thing, "photo" = a Commons search for a concept.
    source: Literal["portrait", "photo"] = "portrait"
    # manim: a parametric 3Blue1Brown-style clip (descent, network_flow), rendered locally before the reel renders.
    template: Literal["descent", "network_flow"] | None = None
    params: dict[str, Any] = Field(default_factory=dict)
    prompt: str | None = None
    seed: int | None = None
    engine: Literal["wan", "ltx"] | None = None
    treatment: Literal["kenBurns", "parallax", "cutout"] | None = None
    grade: GradeLook | None = None
    credit: str | None = None
    locked: bool = False


class VisualWorld(BaseModel):
    kit: WorldKit
    params: dict[str, Any] = Field(default_factory=dict)


class VisualCamera(BaseModel):
    move: CameraMove
    at: float | str | None = None
    dur: float = Field(default=2.5, gt=0, le=30)
    amount: float = Field(default=0.1, ge=0, le=1)


class VisualCue(BaseModel):
    at: float | str | None = None
    do: CueName
    value: str | None = None


class VisualGrade(BaseModel):
    look: GradeLook | None = None
    grain: float = Field(default=0.0, ge=0, le=1)
    vignette: float = Field(default=0.35, ge=0, le=1)


class VisualTransition(BaseModel):
    kind: TransitionKind = "none"
    hue: float | None = Field(default=None, ge=0, le=360)


class VisualHero(BaseModel):
    """Big on-screen line that replaces the pattern card when ``overlay`` is ``hero``."""

    text: str = Field(max_length=60)
    sub: str | None = Field(default=None, max_length=80)
    emph: str | None = Field(default=None, max_length=30)  # the word that pops in the accent colour
    at: float | str | None = None
    pos: Literal["top", "center"] = "top"


Overlay = Literal["hero", "pattern", "none"]


MotifKind = Literal["icon", "curve", "sliders", "bars", "counter", "clip", "lottie"]


class VisualMotif(BaseModel):
    """A small animated graphic that appears on a spoken word.

    ``curve`` runs real gradient descent (value = learning rate), ``sliders`` wiggles a knob bank,
    ``bars`` grows to ``value``, ``counter`` counts up to ``value``; ``icon`` plays a bundled Lottie icon;
    ``lottie`` plays a custom full-colour Lottie (public/lottie/<icon>.json) at ``size`` px wide; ``clip`` is a glass "diagram card" playing a video: a Manim ``template`` (rendered on prepare) or a
    ready ``src`` (e.g. an explainer-video render).
    """

    kind: MotifKind = "icon"
    icon: str | None = Field(default=None, max_length=40)
    value: str | None = Field(default=None, max_length=24)
    label: str | None = Field(default=None, max_length=30)
    at: float | str | None = None
    dur: float | None = Field(default=None, ge=0.8, le=30)
    x: float = Field(default=0.5, ge=0, le=1)
    y: float = Field(default=0.5, ge=0.3, le=0.62)
    size: int = Field(default=300, ge=160, le=1060)
    color: str | None = Field(default=None, pattern=r"^#[0-9a-fA-F]{6}$")
    # clip cards
    template: str | None = Field(default=None, max_length=40)
    params: dict[str, Any] = Field(default_factory=dict)
    src: str | None = Field(default=None, max_length=300)
    aspect: Literal["4:3", "16:9", "1:1"] = "4:3"
    width: int = Field(default=1000, ge=400, le=1060)
    credit: str | None = Field(default=None, max_length=200)
    locked: bool = False

    @model_validator(mode="after")
    def _needs(self) -> "VisualMotif":
        if self.kind in {"icon", "lottie"} and not self.icon:
            raise ValueError(f"motif kind {self.kind} needs an icon id")
        if self.kind == "clip" and not (self.template or self.src):
            raise ValueError("motif kind clip needs a template or a src")
        return self


class VisualShot(BaseModel):
    """A cut inside a scene: from ``at`` (seconds or ``word:x``) this shot replaces the scene's base backdrop/world."""

    at: float | str
    backdrop: VisualBackdrop | None = None
    world: VisualWorld | None = None
    camera: list[VisualCamera] = Field(default_factory=list, max_length=6)
    grade: VisualGrade | None = None
    cut: Literal["flash", "whip", "none"] = "flash"


class SceneVisual(BaseModel):
    # hero: the visual is the star, a short headline overlays it. pattern: keep the full
    # template card (code, tables, diagrams). none: visual and captions only.
    overlay: Overlay = "hero"
    hero: VisualHero | None = None
    backdrop: VisualBackdrop | None = None
    world: VisualWorld | None = None
    camera: list[VisualCamera] = Field(default_factory=list, max_length=8)
    shots: list[VisualShot] = Field(default_factory=list, max_length=5)
    motifs: list[VisualMotif] = Field(default_factory=list, max_length=14)
    cues: list[VisualCue] = Field(default_factory=list, max_length=8)
    grade: VisualGrade | None = None
    transitionOut: VisualTransition | None = None
    locked: bool = False


def _norm_word(text: str) -> str:
    return "".join(ch for ch in text if ch.isalnum() or ch == "'").lower()


def anchor_words(visual: SceneVisual) -> list[str]:
    """Every ``word:`` anchor used by a visual block."""
    anchors: list[str] = []
    items: list[Any] = [*visual.camera, *visual.cues, *visual.shots, *visual.motifs]
    items += [c for sh in visual.shots for c in sh.camera]
    for item in items:
        if isinstance(item.at, str) and item.at.startswith("word:"):
            anchors.append(item.at[5:])
    if visual.hero and isinstance(visual.hero.at, str) and visual.hero.at.startswith("word:"):
        anchors.append(visual.hero.at[5:])
    if visual.world:
        for key in ("descentAt",):
            value = visual.world.params.get(key)
            if isinstance(value, str) and value.startswith("word:"):
                anchors.append(value[5:])
    return anchors


class SceneBase(BaseModel):
    id: str
    narration: str
    caption: str | None = None
    emotion: EmotionName | None = None
    tail_s: float = 0.5
    duration: float | None = None
    visual: SceneVisual | None = None

    @model_validator(mode="after")
    def _visual_anchors(self) -> SceneBase:
        if self.visual is None:
            return self
        spoken = {_norm_word(w) for w in self.narration.split()}
        for word in anchor_words(self.visual):
            if _norm_word(word) not in spoken:
                raise ValueError(f"visual anchor word:{word} is not in the narration of scene {self.id}")  # noqa: E501
        return self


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
            if isinstance(scenes, list) and 0 <= index < len(scenes) and isinstance(scenes[index], dict):  # noqa: E501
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
