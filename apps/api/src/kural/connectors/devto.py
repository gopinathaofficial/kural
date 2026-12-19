"""dev.to articles API."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from kural.config import Settings
from kural.connectors.base import SourceDoc
from kural.connectors.fixtures import load_fixture_docs
from kural.connectors.http import get_json, new_client
from kural.connectors.parse import as_int, clip, parse_datetime
from kural.connectors.pillars import PILLAR_DEVTO_TAGS

ARTICLES = "https://dev.to/api/articles"
SEARCH = "https://dev.to/search/feed_content"


class DevtoConnector:
    source_type = "devto"

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    async def search(
        self, query: str, *, since: datetime | None = None, limit: int = 10
    ) -> list[SourceDoc]:
        del since
        if self.settings.fake_social:
            return load_fixture_docs("devto", kind="search")[:limit]
        async with new_client() as client:
            try:
                payload = await get_json(
                    client, SEARCH, params={"q": query, "per_page": limit, "page": 0}
                )
                rows = payload.get("result") if isinstance(payload, dict) else payload
            except Exception:
                rows = await get_json(client, ARTICLES, params={"per_page": limit, "tag": query})
        if not isinstance(rows, list):
            rows = []
        return [_article(row) for row in rows if isinstance(row, dict)][:limit]

    async def fetch(self, external_id_or_url: str) -> SourceDoc:
        if self.settings.fake_social:
            return load_fixture_docs("devto", kind="search")[0]
        ident = external_id_or_url.rstrip("/").split("/")[-1]
        async with new_client() as client:
            payload = await get_json(client, f"{ARTICLES}/{ident}")
        return _article(payload)

    async def trending(self, *, pillar: str | None = None, limit: int = 20) -> list[SourceDoc]:
        if self.settings.fake_social:
            return load_fixture_docs("devto", kind="trending")[:limit]
        tag = PILLAR_DEVTO_TAGS.get(pillar or "", "programming")
        async with new_client() as client:
            payload = await get_json(
                client, ARTICLES, params={"tag": tag, "top": 7, "per_page": limit}
            )
        rows = payload if isinstance(payload, list) else []
        return [_article(row) for row in rows][:limit]


def _article(row: dict[str, Any]) -> SourceDoc:
    user = row.get("user") or {}
    return SourceDoc(
        source_type="devto",
        external_id=str(row.get("id") or ""),
        url=str(row.get("url") or row.get("canonical_url") or ""),
        title=str(row.get("title") or ""),
        text=clip(str(row.get("description") or row.get("body_markdown") or "")),
        author=user.get("username") if isinstance(user, dict) else row.get("user"),
        published_at=parse_datetime(row.get("published_at") or row.get("published_timestamp")),
        engagement={
            "reactions": as_int(
                row.get("public_reactions_count") or row.get("positive_reactions_count")
            ),
            "comments": as_int(row.get("comments_count")),
        },
        raw=row,
    )
