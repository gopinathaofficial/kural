"""Shared connector types and the SourceConnector protocol."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal, Protocol

from pydantic import BaseModel, Field

SourceType = Literal[
    "web",
    "reddit",
    "github",
    "hn",
    "youtube",
    "stackoverflow",
    "devto",
    "arxiv",
    "hf_papers",
    "lobsters",
    "rss",
    "x",
    "linkedin",
]

SOCIAL_SOURCE_TYPES = frozenset({"reddit", "x", "linkedin", "hn"})


class SourceDoc(BaseModel):
    source_type: SourceType
    external_id: str
    url: str
    title: str
    text: str = ""
    author: str | None = None
    published_at: datetime | None = None
    engagement: dict[str, int] = Field(default_factory=dict)
    raw: dict[str, Any] = Field(default_factory=dict)


class SourceConnector(Protocol):
    source_type: str

    async def search(
        self, query: str, *, since: datetime | None = None, limit: int = 10
    ) -> list[SourceDoc]: ...

    async def fetch(self, external_id_or_url: str) -> SourceDoc: ...

    async def trending(self, *, pillar: str | None = None, limit: int = 20) -> list[SourceDoc]: ...
