"""arXiv Atom API parsed with feedparser."""

from __future__ import annotations

from datetime import datetime
from typing import Any
from urllib.parse import quote_plus

import feedparser

from kural.config import Settings
from kural.connectors.base import SourceDoc
from kural.connectors.fixtures import load_fixture_docs
from kural.connectors.http import get_text, new_client
from kural.connectors.parse import clip, parse_datetime

QUERY = "http://export.arxiv.org/api/query"


class ArxivConnector:
    source_type = "arxiv"

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    async def search(
        self, query: str, *, since: datetime | None = None, limit: int = 10
    ) -> list[SourceDoc]:
        del since
        if self.settings.fake_social:
            return load_fixture_docs("arxiv", kind="search")[:limit]
        url = (
            f"{QUERY}?search_query=all:{quote_plus(query)}"
            f"&sortBy=submittedDate&sortOrder=descending&max_results={limit}"
        )
        async with new_client(headers={"Accept": "application/atom+xml"}) as client:
            xml = await get_text(client, url)
        return parse_arxiv_feed(xml)[:limit]

    async def fetch(self, external_id_or_url: str) -> SourceDoc:
        if self.settings.fake_social:
            return load_fixture_docs("arxiv", kind="search")[0]
        ident = external_id_or_url.rstrip("/").split("/")[-1]
        url = f"{QUERY}?id_list={ident}"
        async with new_client(headers={"Accept": "application/atom+xml"}) as client:
            xml = await get_text(client, url)
        docs = parse_arxiv_feed(xml)
        if not docs:
            raise LookupError(external_id_or_url)
        return docs[0]

    async def trending(self, *, pillar: str | None = None, limit: int = 20) -> list[SourceDoc]:
        del pillar
        if self.settings.fake_social:
            return load_fixture_docs("arxiv", kind="trending")[:limit]
        url = (
            f"{QUERY}?search_query=cat:cs.AI+OR+cat:cs.LG+OR+cat:cs.DC"
            f"&sortBy=submittedDate&sortOrder=descending&max_results={limit}"
        )
        async with new_client(headers={"Accept": "application/atom+xml"}) as client:
            xml = await get_text(client, url)
        return parse_arxiv_feed(xml)[:limit]


def parse_arxiv_feed(xml: str) -> list[SourceDoc]:
    parsed = feedparser.parse(xml)
    docs: list[SourceDoc] = []
    for entry in parsed.entries:
        docs.append(_entry(entry))
    return docs


def _entry(entry: Any) -> SourceDoc:
    link = str(getattr(entry, "id", "") or getattr(entry, "link", "") or "")
    ident = link.rstrip("/").split("/")[-1]
    authors = getattr(entry, "authors", None) or []
    author = None
    if authors:
        first = authors[0]
        author = first.get("name") if isinstance(first, dict) else str(first)
    return SourceDoc(
        source_type="arxiv",
        external_id=ident,
        url=link.replace("http://", "https://"),
        title=clip(str(getattr(entry, "title", "") or ""), 300),
        text=clip(str(getattr(entry, "summary", "") or "")),
        author=author,
        published_at=parse_datetime(
            getattr(entry, "published", None) or getattr(entry, "updated", None)
        ),
        engagement={},
        raw={"arxiv_id": ident},
    )
