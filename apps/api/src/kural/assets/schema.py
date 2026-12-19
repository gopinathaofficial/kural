"""Pydantic contracts for every studio asset kind."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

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
        doc = {"reel": doc, "captions": {}}
    return model.model_validate(doc)


def assets_json_schema() -> dict[str, Any]:
    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "title": "KuralAssets",
        "$defs": {name: model.model_json_schema() for name, model in DOC_MODELS.items()},
    }
