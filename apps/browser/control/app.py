"""Browser control API: health, visible navigation, session checks, logout."""

from __future__ import annotations

from typing import Any

import httpx
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

app = FastAPI(title="Kural Browser Control", version="0.2.0")

CDP_HTTP = "http://127.0.0.1:9222"
SITES = ("x", "linkedin", "reddit", "github")
LOGIN_URLS = {
    "x": "https://x.com/i/flow/login",
    "linkedin": "https://www.linkedin.com/login",
    "reddit": "https://www.reddit.com/login",
    "github": "https://github.com/login",
}
COOKIE_DOMAINS = {
    "x": [".x.com", "x.com", ".twitter.com", "twitter.com"],
    "linkedin": [".linkedin.com", "linkedin.com", ".www.linkedin.com"],
    "reddit": [".reddit.com", "reddit.com", ".www.reddit.com"],
    "github": [".github.com", "github.com"],
}


class OpenBody(BaseModel):
    url: str


@app.get("/health")
def health() -> dict[str, Any]:
    cdp = False
    try:
        response = httpx.get(f"{CDP_HTTP}/json/version", timeout=2.0)
        cdp = response.status_code == 200
    except Exception:
        cdp = False
    return {"status": "ok" if cdp else "degraded", "cdp": cdp}


@app.post("/open")
async def open_url(body: OpenBody) -> dict[str, str]:
    from playwright.async_api import async_playwright

    async with async_playwright() as playwright:
        browser = await playwright.chromium.connect_over_cdp(CDP_HTTP)
        context = browser.contexts[0] if browser.contexts else await browser.new_context()
        page = context.pages[0] if context.pages else await context.new_page()
        await page.goto(body.url, wait_until="domcontentloaded", timeout=30000)
        return {"url": page.url}


@app.get("/sessions")
async def sessions() -> list[dict[str, Any]]:
    from playwright.async_api import async_playwright

    results: list[dict[str, Any]] = []
    async with async_playwright() as playwright:
        browser = await playwright.chromium.connect_over_cdp(CDP_HTTP)
        context = browser.contexts[0] if browser.contexts else await browser.new_context()
        for site in SITES:
            page = await context.new_page()
            try:
                logged_in, label = await _check_site(page, site)
            except Exception:
                logged_in, label = False, None
            finally:
                await page.close()
            results.append({"site": site, "logged_in": logged_in, "account_label": label})
    return results


@app.post("/sessions/{site}/logout")
async def logout(site: str) -> dict[str, Any]:
    if site not in COOKIE_DOMAINS:
        raise HTTPException(404, "unknown site")
    from playwright.async_api import async_playwright

    async with async_playwright() as playwright:
        browser = await playwright.chromium.connect_over_cdp(CDP_HTTP)
        context = browser.contexts[0] if browser.contexts else await browser.new_context()
        for domain in COOKIE_DOMAINS[site]:
            await context.clear_cookies(domain=domain)
    return {"site": site, "logged_in": False}


async def _check_site(page: Any, site: str) -> tuple[bool, str | None]:
    if site == "x":
        await page.goto("https://x.com/home", wait_until="domcontentloaded", timeout=25000)
        handle = await page.query_selector('[data-testid="SideNav_AccountSwitcher_Button"]')
        label = None
        if handle is not None:
            label = (await handle.inner_text())[:80] or "x"
        return handle is not None, label
    if site == "linkedin":
        await page.goto("https://www.linkedin.com/feed/", wait_until="domcontentloaded", timeout=25000)
        logged_in = "/login" not in page.url
        return logged_in, "linkedin" if logged_in else None
    if site == "reddit":
        await page.goto("https://www.reddit.com/", wait_until="domcontentloaded", timeout=25000)
        menu = await page.query_selector(
            "#expand-user-drawer-button, [id*='USER_DROPDOWN'], button[aria-label*='User']"
        )
        label = None
        if menu is not None:
            label = (await menu.get_attribute("aria-label")) or "reddit"
        return menu is not None, label
    await page.goto("https://github.com/", wait_until="domcontentloaded", timeout=25000)
    meta = await page.query_selector('meta[name="user-login"]')
    content = (await meta.get_attribute("content")) if meta is not None else ""
    logged_in = bool(content)
    return logged_in, content or None
