"""Pydantic contracts for every studio asset kind."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

from kural.reel.schema import require_valid_reel

ASSET_KINDS: tuple[str, ...] = (
    "reel",
    "carousel",
    "image_post",
    "thread",
    "linkedin",
    "yt_long",
    "blog",
    "linkedin_doc",
    "thumbnail",
)

PACK_FORMATS: tuple[str, ...] = (
    "reel",
    "carousel",
    "image_post",
    "thread",
    "linkedin",
    "yt_long",
    "blog",
)

STILL_FORMATS = frozenset({"carousel", "image_post", "linkedin_doc", "thumbnail"})
TEXT_FORMATS = frozenset({"thread", "linkedin", "blog", "yt_long"})
RENDERABLE_FORMATS = STILL_FORMATS | {"reel"}


FORMAT_REGISTRY: dict[str, dict[str, object]] = {
    "reel": {"editor": "timeline", "render": True, "export": "mp4"},
    "carousel": {"editor": "slides", "render": True, "export": "png_pdf"},
    "image_post": {"editor": "slide", "render": True, "export": "png"},
    "thread": {"editor": "posts", "render": False, "export": "text"},
    "linkedin": {"editor": "text", "render": False, "export": "text"},
    "yt_long": {"editor": "script", "render": False, "export": "script"},
    "blog": {"editor": "markdown", "render": False, "export": "text"},
    "linkedin_doc": {"editor": "slides", "render": True, "export": "png_pdf"},
    "thumbnail": {"editor": "thumbnail", "render": True, "export": "png"},
}


def selected_formats(formats: list[str]) -> list[str]:
    if not formats or any(kind not in PACK_FORMATS for kind in formats):
        raise ValueError("Select at least one supported draft format.")
    return list(dict.fromkeys(formats))


SlideKind = Literal[
    "cover",
    "concept",
    "code",
    "diagram",
    "list",
    "compare",
    "stat",
    "quote",
    "recap",
    "cta",
]


class CodeBlock(BaseModel):
    lang: str = "python"
    lines: list[str] = Field(default_factory=list)
    highlight: list[int] = Field(default_factory=list)


class DiagramNode(BaseModel):
    id: str
    label: str
    icon: str | None = None


class DiagramEdge(BaseModel):
    from_: str = Field(alias="from")
    to: str
    label: str | None = None

    model_config = {"populate_by_name": True}


class DiagramSpec(BaseModel):
    mermaid: str | None = None
    nodes: list[DiagramNode] = Field(default_factory=list)
    edges: list[DiagramEdge] = Field(default_factory=list)


class CompareSide(BaseModel):
    title: str
    items: list[str] = Field(default_factory=list)


class CompareSpec(BaseModel):
    left: CompareSide
    right: CompareSide


class StatSpec(BaseModel):
    value: str
    label: str
    source: str | None = None


class CarouselSlide(BaseModel):
    kind: SlideKind
    title: str = Field(max_length=70)
    body: str | None = Field(default=None, max_length=280)
    bullets: list[str] = Field(default_factory=list, max_length=5)
    code: CodeBlock | None = None
    diagram: DiagramSpec | None = None
    compare: CompareSpec | None = None
    stat: StatSpec | None = None
    image_prompt: str | None = None
    image_path: str | None = None
    alt: str = ""


class CarouselDoc(BaseModel):
    slides: list[CarouselSlide] = Field(min_length=3, max_length=10)
    caption: str
    hashtags: list[str] = Field(default_factory=list)


class ImagePostDoc(BaseModel):
    template: Literal["quote", "code_card", "cheat_sheet", "stat", "diagram"]
    slide: CarouselSlide
    caption: str
    hashtags: list[str] = Field(default_factory=list)
    size: Literal["1080x1350", "1080x1080"] = "1080x1350"


class ThreadPost(BaseModel):
    text: str = Field(max_length=1000)
    media: Literal["none", "code_card", "diagram", "carousel_slide"] = "none"
    slide_ref: int | None = None


class ThreadDoc(BaseModel):
    posts: list[ThreadPost] = Field(min_length=3, max_length=12)


class LinkedInPostDoc(BaseModel):
    text: str = Field(max_length=3000)
    hook_line: str
    attach: Literal["none", "image", "document", "video"] = "none"


class LinkedInDocDoc(BaseModel):
    title: str
    slides: list[CarouselSlide]


class Chapter(BaseModel):
    t: str
    title: str


class YtSection(BaseModel):
    title: str
    narration: str
    visual: str = ""


class YtLongDoc(BaseModel):
    title: str
    description: str
    chapters: list[Chapter] = Field(default_factory=list)
    script: list[YtSection] = Field(default_factory=list)
    broll_notes: list[str] = Field(default_factory=list)
    tags: list[str] = Field(default_factory=list)


class BlogDoc(BaseModel):
    title: str
    slug: str
    markdown: str
    meta_description: str


class ThumbVariant(BaseModel):
    hook_text: str
    layout: Literal["face_left", "big_text", "split"]
    emoji: str | None = None
    bg_prompt: str | None = None
    format: Literal["youtube", "shorts"] = "youtube"


class ThumbnailDoc(BaseModel):
    variants: list[ThumbVariant] = Field(min_length=3, max_length=3)
    picked: int | None = None


class ReelAssetDoc(BaseModel):
    reel: dict[str, Any]
    captions: dict[str, Any] = Field(default_factory=dict)


class PackCritique(BaseModel):
    hook: int = Field(ge=0, le=10)
    accuracy: int = Field(ge=0, le=10)
    clarity: int = Field(ge=0, le=10)
    format_fit: int = Field(ge=0, le=10)
    brand_voice: int = Field(ge=0, le=10)
    notes: str = ""

    def values(self) -> list[int]:
        return [self.hook, self.accuracy, self.clarity, self.format_fit, self.brand_voice]

    @property
    def average(self) -> float:
        vals = self.values()
        return sum(vals) / len(vals)

    def failed(self) -> bool:
        return any(value < 7 for value in self.values()) or self.average < 8


class AltTextItem(BaseModel):
    index: int
    alt: str = Field(max_length=250)


class AltTexts(BaseModel):
    items: list[AltTextItem] = Field(default_factory=list)


DOC_MODELS: dict[str, type[BaseModel]] = {
    "reel": ReelAssetDoc,
    "carousel": CarouselDoc,
    "image_post": ImagePostDoc,
    "thread": ThreadDoc,
    "linkedin": LinkedInPostDoc,
    "linkedin_doc": LinkedInDocDoc,
    "yt_long": YtLongDoc,
    "blog": BlogDoc,
    "thumbnail": ThumbnailDoc,
}


def parse_asset_doc(kind: str, doc: dict[str, Any]) -> BaseModel:
    model = DOC_MODELS.get(kind)
    if model is None:
        raise ValueError(f"unknown asset kind {kind!r}")
    if kind == "reel" and "reel" not in doc and "scenes" in doc:
        doc = {"reel": doc, "captions": doc.get("captions") or {}}
    if kind == "image_post" and "slide" not in doc and isinstance(doc.get("slides"), list):
        slides = doc.get("slides") or []
        if slides:
            doc = {**doc, "slide": slides[0]}
    if (
        kind in {"carousel", "linkedin_doc"}
        and "slides" not in doc
        and isinstance(doc.get("slide"), dict)
    ):
        doc = {**doc, "slides": [doc["slide"]]}
    parsed = model.model_validate(doc)
    if kind == "reel":
        reel = parsed.reel if isinstance(parsed, ReelAssetDoc) else None
        require_valid_reel(reel if isinstance(reel, dict) else {})
    return parsed


def assets_json_schema() -> dict[str, Any]:
    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "title": "KuralAssets",
        "$defs": {name: model.model_json_schema() for name, model in DOC_MODELS.items()},
    }
