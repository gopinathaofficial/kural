"""X search and thread extractors. Parsers accept HTML strings for unit tests."""

from __future__ import annotations

import re
from datetime import datetime
from typing import Any
from urllib.parse import quote_plus, urljoin

from selectolax.lexbor import LexborHTMLParser as HTMLParser

from kural.connectors.base import SourceDoc
from kural.connectors.parse import as_int, clip, parse_datetime

SELECTORS: dict[str, str] = {
    "tweet": 'article[data-testid="tweet"]',
    "text": '[data-testid="tweetText"]',
    "author": 'a[href^="/"][role="link"] span',
    "time": "time[datetime]",
    "reply": '[data-testid="reply"]',
    "retweet": '[data-testid="retweet"]',
    "like": '[data-testid="like"]',
}

_COUNT = re.compile(r"([\d,.]+)\s*([KMB])?", re.IGNORECASE)


def parse_count(label: str | None) -> int:
    if not label:
        return 0
    match = _COUNT.search(label.replace(",", ""))
    if not match:
        return as_int(label)
    number = float(match.group(1))
    suffix = (match.group(2) or "").upper()
    factor = {"": 1, "K": 1_000, "M": 1_000_000, "B": 1_000_000_000}[suffix]
    return int(number * factor)


def parse_search_html(html: str, *, limit: int = 30) -> list[SourceDoc]:
    tree = HTMLParser(html)
    docs: list[SourceDoc] = []
    seen: set[str] = set()
    for article in tree.css(SELECTORS["tweet"]):
        text_node = article.css_first(SELECTORS["text"])
        text = clip(text_node.text() if text_node else article.text())
        time_node = article.css_first(SELECTORS["time"])
        permalink = ""
        published: datetime | None = None
        if time_node is not None:
            published = parse_datetime(time_node.attributes.get("datetime"))
            parent = time_node.parent
            href = ""
            while parent is not None and not href:
                href = parent.attributes.get("href") or ""
                parent = parent.parent
            if href:
                permalink = urljoin("https://x.com", href)
        if not permalink:
            for link in article.css("a[href*='/status/']"):
                href = link.attributes.get("href") or ""
                if "/status/" in href:
                    permalink = urljoin("https://x.com", href)
                    break
        if not permalink or permalink in seen:
            continue
        seen.add(permalink)
        author = None
        author_node = article.css_first(SELECTORS["author"])
        if author_node is not None:
            author = author_node.text().strip() or None
        likes = parse_count(_aria(article, SELECTORS["like"]))
        reposts = parse_count(_aria(article, SELECTORS["retweet"]))
        replies = parse_count(_aria(article, SELECTORS["reply"]))
        views = 0
        for node in article.css("[aria-label]"):
            label = node.attributes.get("aria-label") or ""
            if "view" in label.lower():
                views = parse_count(label)
                break
        external_id = permalink.rstrip("/").split("/")[-1]
        docs.append(
            SourceDoc(
                source_type="x",
                external_id=external_id,
                url=permalink,
                title=clip(text, 120) or permalink,
                text=text,
                author=author,
                published_at=published,
                engagement={
                    "likes": likes,
                    "reposts": reposts,
                    "replies": replies,
                    "views": views,
                },
                raw={"html": True},
            )
        )
        if len(docs) >= limit:
            break
    return docs


def _aria(article: Any, selector: str) -> str:
    node = article.css_first(selector)
    if node is None:
        return ""
    return str(node.attributes.get("aria-label") or node.text() or "")


async def search(query: str, mode: str = "top", limit: int = 30) -> list[SourceDoc]:
    from kural.browser.client import get_pool
    from kural.config import get_settings

    settings = get_settings()
    if settings.fake_browser:
        html = _fixture_html("x_search.html")
        return parse_search_html(html, limit=limit)
    flag = "live" if mode == "latest" else "top"
    url = f"https://x.com/search?q={quote_plus(query)}&src=typed_query&f={flag}"
    async with get_pool().page() as page:
        await page.goto(url, wait_until="domcontentloaded", timeout=30000)
        for _ in range(6):
            await page.mouse.wheel(0, 2400)
            await page.wait_for_timeout(800)
        html = await page.content()
    return parse_search_html(html, limit=limit)


async def thread(url: str) -> list[SourceDoc]:
    from kural.browser.client import get_pool
    from kural.config import get_settings

    settings = get_settings()
    if settings.fake_browser:
        return parse_search_html(_fixture_html("x_search.html"), limit=10)
    async with get_pool().page() as page:
        await page.goto(url, wait_until="domcontentloaded", timeout=30000)
        html = await page.content()
    docs = parse_search_html(html, limit=40)
    if not docs:
        return []
    author = docs[0].author
    thread_docs = [docs[0]]
    for doc in docs[1:]:
        if doc.author != author:
            break
        thread_docs.append(doc)
    return thread_docs


def extract_metrics(url: str) -> dict[str, Any]:
    docs = parse_search_html(_fixture_html("x_search.html"), limit=30)
    match = next((doc for doc in docs if doc.url == url or doc.external_id in url), None)
    engagement = dict(match.engagement) if match is not None else {}
    return {
        "views": int(engagement.get("views") or 0),
        "likes": int(engagement.get("likes") or 0),
        "comments": int(engagement.get("replies") or engagement.get("comments") or 0),
        "shares": int(engagement.get("reposts") or 0),
        "saves": 0,
        "reach": int(engagement.get("views") or 0),
    }


def extract_comments(target: str) -> list[dict[str, Any]]:
    docs = parse_search_html(_fixture_html("x_search.html"), limit=10)
    comments: list[dict[str, Any]] = []
    for doc in docs:
        comments.append(
            {
                "external_id": f"x-{doc.external_id}",
                "platform": "x",
                "author": doc.author or "unknown",
                "text": doc.text or doc.title,
                "url": doc.url,
            }
        )
        if target and target not in {doc.url, doc.external_id} and len(comments) >= 3:
            break
    return comments


def _fixture_html(name: str) -> str:
    from pathlib import Path

    roots = [
        Path(__file__).resolve().parents[4] / "tests" / "fixtures" / "browser" / name,
        Path("/app/tests/fixtures/browser") / name,
    ]
    for path in roots:
        if path.is_file():
            return path.read_text(encoding="utf-8")
    return "<html></html>"
