"""Web connector wrapping SearXNG search and the existing fetcher."""

from __future__ import annotations

import asyncio
from datetime import datetime

from kural.config import Settings
from kural.connectors.base import SourceDoc
from kural.connectors.fixtures import load_fixture_docs
from kural.connectors.parse import clip
from kural.tools.fetch import fetch_url
from kural.tools.search import SearxngSearch, domain_of


class WebConnector:
    source_type = "web"

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.searcher = SearxngSearch(settings=settings)

    async def search(
        self, query: str, *, since: datetime | None = None, limit: int = 10
    ) -> list[SourceDoc]:
        del since
        if self.settings.fake_social:
            return load_fixture_docs("web", kind="search")[:limit]
        results = await asyncio.to_thread(self.searcher.search, query, limit=limit)
        docs: list[SourceDoc] = []
        for item in results:
            docs.append(
                SourceDoc(
                    source_type="web",
                    external_id=item.url,
                    url=item.url,
                    title=item.title,
                    text=clip(item.snippet),
                    engagement={"domain_score": round(item.score * 10)},
                    raw={"domain": item.domain, "score": item.score},
                )
            )
        return docs[:limit]

    async def fetch(self, external_id_or_url: str) -> SourceDoc:
        if self.settings.fake_social:
            docs = load_fixture_docs("web", kind="search")
            return docs[0]
        page = await asyncio.to_thread(
            fetch_url, external_id_or_url, data_dir=self.settings.data_dir
        )
        return SourceDoc(
            source_type="web",
            external_id=external_id_or_url,
            url=page.url,
            title=page.title or page.url,
            text=clip(page.text, 8000),
            engagement={"domain_score": 10},
            raw={"domain": domain_of(page.url)},
        )

    async def trending(self, *, pillar: str | None = None, limit: int = 20) -> list[SourceDoc]:
        del pillar, limit
        raise NotImplementedError("web has no trending feed")
