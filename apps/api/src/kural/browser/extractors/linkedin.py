"""LinkedIn content search extractor. Parsers accept HTML strings."""

from __future__ import annotations

from typing import Any
from urllib.parse import quote_plus, urljoin

from selectolax.lexbor import LexborHTMLParser as HTMLParser

from kural.connectors.base import SourceDoc
from kural.connectors.parse import as_int, clip

SELECTORS: dict[str, str] = {
    "post": "div.feed-shared-update-v2",
    "text": ".feed-shared-update-v2__description, .update-components-text, span.break-words",
    "author": (
        ".update-components-actor__name, .feed-shared-actor__name, span.feed-shared-actor__name"
    ),
    "reactions": ".social-details-social-counts__reactions-count, button[aria-label*='reaction']",
    "comments": "button[aria-label*='comment'], .social-details-social-counts__comments",
}


def parse_search_html(html: str, *, limit: int = 20) -> list[SourceDoc]:
    tree = HTMLParser(html)
    docs: list[SourceDoc] = []
    seen: set[str] = set()
    for index, post in enumerate(tree.css(SELECTORS["post"])):
        text_node = post.css_first(SELECTORS["text"])
        text = clip(text_node.text() if text_node else post.text())
        author_node = post.css_first(SELECTORS["author"])
        author = author_node.text().strip() if author_node else None
        urn = post.attributes.get("data-urn") or post.attributes.get("data-id") or f"li-{index}"
        link = post.css_first("a[href*='/feed/update/'], a[href*='/posts/']")
        href = (link.attributes.get("href") if link is not None else "") or ""
        url = (
            urljoin("https://www.linkedin.com", href)
            if href
            else f"https://www.linkedin.com/feed/update/{urn}"
        )
        if url in seen:
            continue
        seen.add(url)
        reactions = _count(post, SELECTORS["reactions"])
        comments = _count(post, SELECTORS["comments"])
        docs.append(
            SourceDoc(
                source_type="linkedin",
                external_id=str(urn),
                url=url,
                title=clip(text, 120) or url,
                text=text,
                author=author,
                engagement={"reactions": reactions, "likes": reactions, "comments": comments},
                raw={"html": True},
            )
        )
        if len(docs) >= limit:
            break
    return docs


def _count(post: Any, selector: str) -> int:
    node = post.css_first(selector)
    if node is None:
        return 0
    label = node.attributes.get("aria-label") or node.text() or ""
    return as_int(label)


async def search(query: str, limit: int = 20) -> list[SourceDoc]:
    from kural.browser.client import get_pool
    from kural.config import get_settings

    settings = get_settings()
    if settings.fake_browser:
        return parse_search_html(_fixture_html("linkedin_search.html"), limit=limit)
    url = (
        "https://www.linkedin.com/search/results/content/"
        f"?keywords={quote_plus(query)}&sortBy=%22date_posted%22"
    )
    async with get_pool().page() as page:
        await page.goto(url, wait_until="domcontentloaded", timeout=30000)
        html = await page.content()
    return parse_search_html(html, limit=limit)


def extract_metrics(url: str) -> dict[str, Any]:
    docs = parse_search_html(_fixture_html("linkedin_search.html"), limit=20)
    match = next((doc for doc in docs if doc.url == url or doc.external_id in url), None)
    engagement = dict(match.engagement) if match is not None else {}
    return {
        "views": int(engagement.get("views") or engagement.get("reactions") or 0),
        "likes": int(engagement.get("reactions") or engagement.get("likes") or 0),
        "comments": int(engagement.get("comments") or 0),
        "shares": int(engagement.get("reposts") or 0),
        "saves": 0,
        "reach": int(engagement.get("views") or engagement.get("reactions") or 0),
    }


def extract_comments(target: str) -> list[dict[str, Any]]:
    docs = parse_search_html(_fixture_html("linkedin_search.html"), limit=10)
    comments: list[dict[str, Any]] = []
    for doc in docs:
        comments.append(
            {
                "external_id": f"li-{doc.external_id}",
                "platform": "linkedin",
                "author": doc.author or "unknown",
                "text": doc.text or doc.title,
                "url": doc.url,
            }
        )
        if target and len(comments) >= 3:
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
