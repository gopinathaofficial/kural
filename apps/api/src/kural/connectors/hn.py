"""Hacker News via the Algolia API."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from kural.config import Settings
from kural.connectors.base import SourceDoc
from kural.connectors.fixtures import load_fixture_docs
from kural.connectors.http import get_json, new_client
from kural.connectors.parse import as_int, clip, parse_datetime

SEARCH = "https://hn.algolia.com/api/v1/search"
ITEM = "https://hn.algolia.com/api/v1/items"


class HnConnector:
    source_type = "hn"

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    async def search(
        self, query: str, *, since: datetime | None = None, limit: int = 10
    ) -> list[SourceDoc]:
        if self.settings.fake_social:
            return load_fixture_docs("hn", kind="search")[:limit]
        params: dict[str, Any] = {"query": query, "tags": "story", "hitsPerPage": limit}
        if since is not None:
            params["numericFilters"] = f"created_at_i>{int(since.timestamp())}"
        async with new_client() as client:
            payload = await get_json(client, SEARCH, params=params)
        return [_hit(row) for row in payload.get("hits") or []][:limit]

    async def fetch(self, external_id_or_url: str) -> SourceDoc:
        if self.settings.fake_social:
            docs = load_fixture_docs("hn", kind="search")
            return docs[0]
        item_id = external_id_or_url.rstrip("/").split("=")[-1].split("/")[-1]
        async with new_client() as client:
            payload = await get_json(client, f"{ITEM}/{item_id}")
        return _item(payload)

    async def trending(self, *, pillar: str | None = None, limit: int = 20) -> list[SourceDoc]:
        del pillar
        if self.settings.fake_social:
            return load_fixture_docs("hn", kind="trending")[:limit]
        async with new_client() as client:
            payload = await get_json(
                client, SEARCH, params={"tags": "front_page", "hitsPerPage": limit}
            )
        return [_hit(row) for row in payload.get("hits") or []][:limit]


def _hit(row: dict[str, Any]) -> SourceDoc:
    object_id = str(row.get("objectID") or row.get("story_id") or "")
    url = str(row.get("url") or f"https://news.ycombinator.com/item?id={object_id}")
    return SourceDoc(
        source_type="hn",
        external_id=object_id,
        url=url,
        title=str(row.get("title") or ""),
        text=clip(str(row.get("story_text") or row.get("comment_text") or "")),
        author=row.get("author"),
        published_at=parse_datetime(row.get("created_at") or row.get("created_at_i")),
        engagement={
            "points": as_int(row.get("points")),
            "num_comments": as_int(row.get("num_comments")),
        },
        raw=row,
    )


def _item(row: dict[str, Any]) -> SourceDoc:
    object_id = str(row.get("id") or "")
    return SourceDoc(
        source_type="hn",
        external_id=object_id,
        url=str(row.get("url") or f"https://news.ycombinator.com/item?id={object_id}"),
        title=str(row.get("title") or ""),
        text=clip(str(row.get("text") or "")),
        author=row.get("author"),
        published_at=parse_datetime(row.get("created_at") or row.get("created_at_i")),
        engagement={
            "points": as_int(row.get("points")),
            "num_comments": as_int(len(row.get("children") or [])),
        },
        raw=row,
    )
