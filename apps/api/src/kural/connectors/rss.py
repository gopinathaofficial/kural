"""RSS feeds from engineering blogs."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import feedparser

from kural.config import Settings
from kural.connectors.base import SourceDoc
from kural.connectors.fixtures import load_fixture_docs
from kural.connectors.http import get_text, new_client
from kural.connectors.parse import clip, parse_datetime

DEFAULT_FEEDS = [
    "https://netflixtechblog.com/feed",
    "https://www.uber.com/blog/engineering/rss/",
    "https://blog.cloudflare.com/rss/",
    "https://engineering.fb.com/feed/",
    "https://stripe.com/blog/feed.rss",
    "https://discord.com/blog/rss.xml",
    "https://github.blog/feed/",
    "https://vercel.com/atom",
    "https://react.dev/rss.xml",
    "https://www.postgresql.org/news.rss",
    "https://kubernetes.io/feed.xml",
]


class RssConnector:
    source_type = "rss"

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def _feeds(self) -> list[str]:
        feeds = getattr(self.settings, "rss_feeds", None)
        if isinstance(feeds, list) and feeds:
            return [str(item) for item in feeds]
        return list(DEFAULT_FEEDS)

    async def search(
        self, query: str, *, since: datetime | None = None, limit: int = 10
    ) -> list[SourceDoc]:
        docs = await self.trending(limit=80)
        needle = query.lower()
        matched = [doc for doc in docs if needle in doc.title.lower() or needle in doc.text.lower()]
        if since is not None:
            matched = [
                doc for doc in matched if doc.published_at is None or doc.published_at >= since
            ]
        return matched[:limit]

    async def fetch(self, external_id_or_url: str) -> SourceDoc:
        docs = await self.trending(limit=80)
        for doc in docs:
            if external_id_or_url in {doc.external_id, doc.url}:
                return doc
        raise LookupError(external_id_or_url)

    async def trending(self, *, pillar: str | None = None, limit: int = 20) -> list[SourceDoc]:
        del pillar
        if self.settings.fake_social:
            return load_fixture_docs("rss", kind="trending")[:limit]
        docs: list[SourceDoc] = []
        headers = {"Accept": "application/rss+xml, application/atom+xml, text/xml"}
        async with new_client(headers=headers) as client:
            for feed in self._feeds():
                try:
                    xml = await get_text(client, feed)
                except Exception:
                    continue
                docs.extend(parse_rss(xml, feed))
                if len(docs) >= limit * 3:
                    break
        epoch = datetime.min.replace(tzinfo=UTC)
        docs.sort(key=lambda item: item.published_at or epoch, reverse=True)
        return docs[:limit]


def parse_rss(xml: str, feed_url: str = "") -> list[SourceDoc]:
    parsed = feedparser.parse(xml)
    docs: list[SourceDoc] = []
    for entry in parsed.entries:
        docs.append(_entry(entry, feed_url))
    return docs


def _entry(entry: Any, feed_url: str) -> SourceDoc:
    link = str(getattr(entry, "link", "") or getattr(entry, "id", "") or "")
    summary = str(getattr(entry, "summary", "") or getattr(entry, "description", "") or "")
    return SourceDoc(
        source_type="rss",
        external_id=str(getattr(entry, "id", "") or link),
        url=link,
        title=clip(str(getattr(entry, "title", "") or ""), 300),
        text=clip(summary),
        author=getattr(entry, "author", None),
        published_at=parse_datetime(
            getattr(entry, "published", None) or getattr(entry, "updated", None)
        ),
        engagement={},
        raw={"feed": feed_url},
    )
