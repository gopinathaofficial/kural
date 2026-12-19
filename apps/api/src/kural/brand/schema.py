"""Pydantic models for the brand kit and template gallery."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

CaptionStyle = Literal["karaoke", "bold_pop", "minimal"]
WatermarkPosition = Literal["tl", "tr", "bl", "br"]


class Pillar(BaseModel):
    key: str
    label: str
    accent: str
    icon: str


class BrandColors(BaseModel):
    model_config = ConfigDict(extra="allow")

    primary: str = "#2E5BFF"
    accent2: str = "#10B981"
    ink: str = "#111827"
    bg: str = "#F6F7F9"
    card: str = "#FFFFFF"


class BrandFonts(BaseModel):
    sans: str = "Inter"
    display: str = "Space Grotesk"
    mono: str = "JetBrains Mono"


class BrandWatermark(BaseModel):
    enabled: bool = True
    position: WatermarkPosition = "br"
    opacity: float = 0.35


class BrandSting(BaseModel):
    enabled: bool = False
    duration_s: float = 0.8
    sting_path: str | None = None


class BrandKitIn(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    name: str | None = None
    handle: str | None = None
    mark: str | None = Field(default=None, max_length=3)
    colors: dict[str, str] | None = None
    fonts: dict[str, str] | None = None
    logo_path: str | None = Field(default=None, alias="logoPath")
    caption_style: CaptionStyle | None = Field(default=None, alias="captionStyle")
    watermark: BrandWatermark | None = None
    intro: BrandSting | None = None
    outro: BrandSting | None = None
    pillars: list[Pillar] | None = None
    active: bool | None = None


class BrandKitOut(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: str
    name: str
    handle: str
    mark: str
    colors: dict[str, Any]
    fonts: dict[str, Any]
    logo_path: str | None = Field(alias="logoPath")
    caption_style: CaptionStyle = Field(alias="captionStyle")
    watermark: dict[str, Any]
    intro: dict[str, Any]
    outro: dict[str, Any]
    pillars: list[dict[str, Any]]
    version: int
    active: bool


class TemplateOut(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: str
    kind: str
    name: str
    spec: dict[str, Any]
    preview_path: str | None = Field(default=None, alias="previewPath")
    brand_kit_id: str | None = Field(default=None, alias="brandKitId")


class TemplateIn(BaseModel):
    name: str
    spec: dict[str, Any] = Field(default_factory=dict)
