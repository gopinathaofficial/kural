"""Playwright CDP pool. One process-wide connection, new tab per page()."""

from __future__ import annotations

import asyncio
import random
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any
from urllib.parse import urlparse

from kural.browser.audit import record_audit
from kural.browser.guard import install_guard
from kural.browser.ratelimit import get_limiter
from kural.config import get_settings


class BrowserPool:
    def __init__(self) -> None:
        self._playwright: Any = None
        self._browser: Any = None
        self._lock = asyncio.Lock()

    async def _ensure(self) -> Any:
        async with self._lock:
            if self._browser is not None:
                return self._browser
            from playwright.async_api import async_playwright

            settings = get_settings()
            self._playwright = await async_playwright().start()
            self._browser = await self._playwright.chromium.connect_over_cdp(
                settings.browser_cdp_url
            )
            return self._browser

    @asynccontextmanager
    async def page(self) -> AsyncIterator[Any]:
        browser = await self._ensure()
        context = browser.contexts[0] if browser.contexts else await browser.new_context()
        page = await context.new_page()
        await install_guard(page)
        original_goto = page.goto

        async def guarded_goto(url: str, **kwargs: Any) -> Any:
            await get_limiter().acquire()
            await asyncio.sleep(random.uniform(1.5, 4.0))
            started = time.monotonic()
            ok = True
            try:
                return await original_goto(url, **kwargs)
            except Exception:
                ok = False
                raise
            finally:
                host = urlparse(url).hostname or ""
                site = _site_for(host)
                record_audit(
                    site=site,
                    action="goto",
                    url=url,
                    ok=ok,
                    ms=int((time.monotonic() - started) * 1000),
                )

        page.goto = guarded_goto
        try:
            yield page
        finally:
            await page.close()


def _site_for(host: str) -> str:
    if "x.com" in host or "twitter.com" in host:
        return "x"
    if "linkedin.com" in host:
        return "linkedin"
    if "reddit.com" in host:
        return "reddit"
    if "github.com" in host:
        return "github"
    return host or "web"


_pool: BrowserPool | None = None


def get_pool() -> BrowserPool:
    global _pool
    if _pool is None:
        _pool = BrowserPool()
    return _pool
