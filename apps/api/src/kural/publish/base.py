"""Publisher protocol, request types, and result type."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Literal, Protocol

from pydantic import BaseModel, Field

Platform = Literal["instagram", "youtube", "x", "linkedin"]
PublishFormat = Literal[
    "reel", "short", "video", "image", "carousel", "story", "thread", "text", "document"
]


class MediaFile(BaseModel):
    path: str
    mime: str = "application/octet-stream"
    alt: str = ""
    role: str = ""


class PublishRequest(BaseModel):
    platform: Platform
    format: PublishFormat
    files: list[MediaFile] = Field(default_factory=list)
    caption: dict[str, Any] = Field(default_factory=dict)
    schedule_at: datetime | None = None
    idempotency_key: str


@dataclass
class PostResult:
    platform: str
    status: str
    external_id: str | None = None
    url: str | None = None
    error: str | None = None
    dry_run: bool = False
    warning: str | None = None
    external_ids: list[str] = field(default_factory=list)
    raw: dict[str, Any] = field(default_factory=dict)


class Publisher(Protocol):
    platform: str
    supported_formats: set[str]

    async def publish(self, req: PublishRequest) -> PostResult: ...

    async def delete(self, external_id: str) -> None: ...


class LegacyPublisher(Protocol):
    """Original reel publisher signature kept for the existing render pipeline."""

    platform: str

    async def publish(
        self,
        video_path: str,
        thumb_path: str | None,
        captions: dict[str, Any],
        schedule: datetime | None,
    ) -> PostResult: ...
