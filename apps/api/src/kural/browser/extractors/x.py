"""X extractors. Full Playwright path lands in S2b; parsers accept HTML strings."""

from __future__ import annotations

from kural.connectors.base import SourceDoc

SELECTORS: dict[str, str] = {
    "tweet": 'article[data-testid="tweet"]',
    "text": '[data-testid="tweetText"]',
    "time": "time[datetime]",
}


async def search(query: str, mode: str = "top", limit: int = 30) -> list[SourceDoc]:
    del query, mode, limit
    return []


async def thread(url: str) -> list[SourceDoc]:
    del url
    return []


def parse_search_html(html: str, *, limit: int = 30) -> list[SourceDoc]:
    del html, limit
    return []
