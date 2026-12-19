"""GitHub REST search plus trending scrape and release watch helpers."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from selectolax.lexbor import LexborHTMLParser as HTMLParser

from kural.config import Settings
from kural.connectors.base import SourceDoc
from kural.connectors.fixtures import load_fixture_docs, load_raw_fixture
from kural.connectors.http import get_json, get_text, new_client
from kural.connectors.parse import as_int, clip, parse_datetime

API = "https://api.github.com"
TRENDING = "https://github.com/trending"


class GithubConnector:
    source_type = "github"

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def _headers(self) -> dict[str, str]:
        headers = {"Accept": "application/vnd.github+json"}
        token = self.settings.github_token.get_secret_value().strip()
        if token:
            headers["Authorization"] = f"Bearer {token}"
        return headers

    async def search(
        self, query: str, *, since: datetime | None = None, limit: int = 10
    ) -> list[SourceDoc]:
        del since
        if self.settings.fake_social:
            return load_fixture_docs("github", kind="search")[:limit]
        async with new_client(headers=self._headers()) as client:
            repos = await get_json(
                client,
                f"{API}/search/repositories",
                params={"q": query, "sort": "stars", "per_page": limit},
            )
            issues = await get_json(
                client,
                f"{API}/search/issues",
                params={"q": f"{query} is:discussion", "per_page": max(3, limit // 2)},
            )
        docs = [_repo(row) for row in repos.get("items") or []]
        docs.extend(_issue(row) for row in issues.get("items") or [])
        return docs[:limit]

    async def fetch(self, external_id_or_url: str) -> SourceDoc:
        if self.settings.fake_social:
            return load_fixture_docs("github", kind="search")[0]
        path = external_id_or_url.replace("https://github.com/", "").strip("/")
        async with new_client(headers=self._headers()) as client:
            payload = await get_json(client, f"{API}/repos/{path}")
        return _repo(payload)

    async def trending(self, *, pillar: str | None = None, limit: int = 20) -> list[SourceDoc]:
        del pillar
        if self.settings.fake_social:
            return load_fixture_docs("github", kind="trending")[:limit]
        async with new_client(headers={"Accept": "text/html"}) as client:
            html = await get_text(client, TRENDING, params={"since": "daily"})
        return parse_trending_html(html)[:limit]

    async def releases(self, repo: str, *, per_page: int = 3) -> list[dict[str, Any]]:
        if self.settings.fake_social:
            raw = load_raw_fixture("github", "releases.json")
            rows = raw if isinstance(raw, list) else raw.get(repo) or []
            return list(rows)[:per_page]
        async with new_client(headers=self._headers()) as client:
            payload = await get_json(
                client, f"{API}/repos/{repo}/releases", params={"per_page": per_page}
            )
        return list(payload) if isinstance(payload, list) else []

    async def latest_release(self, repo: str) -> dict[str, Any] | None:
        if self.settings.fake_social:
            raw = load_raw_fixture("github", "releases.json")
            rows = raw if isinstance(raw, list) else raw.get(repo) or raw.get("latest") or []
            if isinstance(rows, dict):
                return rows
            return rows[0] if rows else None
        async with new_client(headers=self._headers()) as client:
            try:
                payload = await get_json(client, f"{API}/repos/{repo}/releases/latest")
            except Exception:
                payload = await get_json(client, f"{API}/repos/{repo}/tags", params={"per_page": 1})
                if isinstance(payload, list) and payload:
                    tag = payload[0]
                    return {
                        "tag_name": tag.get("name"),
                        "name": tag.get("name"),
                        "html_url": f"https://github.com/{repo}/releases/tag/{tag.get('name')}",
                    }
                return None
        return payload if isinstance(payload, dict) else None


def parse_trending_html(html: str) -> list[SourceDoc]:
    tree = HTMLParser(html)
    docs: list[SourceDoc] = []
    for article in tree.css("article.Box-row"):
        link = article.css_first("h2 a") or article.css_first("a")
        if link is None:
            continue
        href = (link.attributes.get("href") or "").strip()
        name = href.strip("/")
        if not name or "/" not in name:
            continue
        desc_node = article.css_first("p")
        stars_node = article.css_first("a[href$='/stargazers']")
        forks_node = article.css_first("a[href$='/forks']")
        docs.append(
            SourceDoc(
                source_type="github",
                external_id=name,
                url=f"https://github.com/{name}",
                title=name,
                text=clip(desc_node.text() if desc_node else ""),
                engagement={
                    "stars": as_int(stars_node.text() if stars_node else 0),
                    "forks": as_int(forks_node.text() if forks_node else 0),
                    "open_issues": 0,
                },
                raw={"html_name": name},
            )
        )
    return docs


def _repo(row: dict[str, Any]) -> SourceDoc:
    full = str(row.get("full_name") or row.get("name") or "")
    return SourceDoc(
        source_type="github",
        external_id=full,
        url=str(row.get("html_url") or f"https://github.com/{full}"),
        title=full,
        text=clip(str(row.get("description") or "")),
        author=(
            (row.get("owner") or {}).get("login") if isinstance(row.get("owner"), dict) else None
        ),
        published_at=parse_datetime(row.get("pushed_at") or row.get("updated_at")),
        engagement={
            "stars": as_int(row.get("stargazers_count")),
            "forks": as_int(row.get("forks_count")),
            "open_issues": as_int(row.get("open_issues_count")),
        },
        raw=row,
    )


def _issue(row: dict[str, Any]) -> SourceDoc:
    return SourceDoc(
        source_type="github",
        external_id=str(row.get("id") or row.get("number") or ""),
        url=str(row.get("html_url") or ""),
        title=str(row.get("title") or ""),
        text=clip(str(row.get("body") or "")),
        author=(row.get("user") or {}).get("login") if isinstance(row.get("user"), dict) else None,
        published_at=parse_datetime(row.get("created_at")),
        engagement={"stars": 0, "forks": 0, "open_issues": as_int(row.get("comments"))},
        raw=row,
    )
