"""Block posting mutations unless BROWSER_ALLOW_POSTING is true."""

from __future__ import annotations

from typing import Any
from urllib.parse import urlparse

from kural.config import get_settings

MUTATION_MARKERS = (
    "CreateTweet",
    "FavoriteTweet",
    "DeleteTweet",
    "CreateRetweet",
    "CreateBookmark",
)


def is_blocked_mutation(method: str, url: str) -> bool:
    if method.upper() == "GET":
        return False
    parsed = urlparse(url)
    host = (parsed.hostname or "").lower()
    path = parsed.path or ""
    full = url.lower()
    if "x.com" in host or "twitter.com" in host:
        if "/i/api/graphql/" in path or "/i/api/graphql/" in full:
            return True
        if any(marker.lower() in full for marker in MUTATION_MARKERS):
            return True
    return "linkedin.com" in host and "voyager" in full and method.upper() == "POST"


async def install_guard(page: Any) -> None:
    settings = get_settings()
    if settings.browser_allow_posting:
        return

    async def handler(route: Any) -> None:
        request = route.request
        if is_blocked_mutation(request.method, request.url):
            await route.abort()
            return
        await route.continue_()

    await page.route("**/*", handler)
