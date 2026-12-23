"""SearXNG JSON search with URL dedupe and domain scoring."""

from __future__ import annotations

from typing import Protocol
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

import httpx
from pydantic import BaseModel

from kural.config import Settings, get_settings
from kural.llm.budget import charge_search
from kural.telemetry import traced

_TRACKING_PREFIXES = ("utm_",)
_TRACKING_KEYS = {"fbclid", "gclid", "mc_cid", "mc_eid", "igshid"}
_ALLOW_BOOST = 1.5
_DENY_PENALTY = 2.0
_DOCS_BOOST = 0.75


class SearchResult(BaseModel):
    url: str
    title: str
    snippet: str
    domain: str
    score: float


class SearchProvider(Protocol):
    def search(self, query: str, *, limit: int = 8) -> list[SearchResult]:
        """Return scored, deduped results for ``query``."""


def normalize_url(url: str) -> str:
    """Canonical form used for dedupe and cache keys."""
    parsed = urlparse(url.strip())
    scheme = (parsed.scheme or "https").lower()
    host = (parsed.hostname or "").lower()
    if host.startswith("www."):
        host = host[4:]
    port = parsed.port
    if port and not ((scheme == "http" and port == 80) or (scheme == "https" and port == 443)):
        netloc = f"{host}:{port}"
    else:
        netloc = host
    path = parsed.path or "/"
    if path != "/" and path.endswith("/"):
        path = path.rstrip("/")
    kept: list[tuple[str, str]] = []
    for key, value in parse_qsl(parsed.query, keep_blank_values=True):
        lowered = key.lower()
        if lowered in _TRACKING_KEYS or lowered.startswith(_TRACKING_PREFIXES):
            continue
        kept.append((key, value))
    query = urlencode(kept)
    return urlunparse((scheme, netloc, path, "", query, ""))


def domain_of(url: str) -> str:
    host = (urlparse(url).hostname or "").lower()
    if host.startswith("www."):
        host = host[4:]
    return host


def domain_matches(domain: str, patterns: list[str]) -> bool:
    for pattern in patterns:
        item = pattern.lower().lstrip(".")
        if domain == item or domain.endswith("." + item):
            return True
    return False


def score_domain(domain: str, base: float, settings: Settings) -> float:
    """Boost allow-listed and docs hosts; penalize deny-listed content farms."""
    score = base
    if domain_matches(domain, settings.search_allow_domains):
        score += _ALLOW_BOOST
    elif domain.startswith("docs.") or domain.endswith(".readthedocs.io"):
        score += _DOCS_BOOST
    if domain_matches(domain, settings.search_deny_domains):
        score -= _DENY_PENALTY
    return score


class SearxngSearch:
    """SearchProvider backed by a local SearXNG instance (``format=json``)."""

    def __init__(
        self,
        base_url: str | None = None,
        *,
        settings: Settings | None = None,
        client: httpx.Client | None = None,
        timeout_s: float = 15.0,
    ) -> None:
        self.settings = settings or get_settings()
        self.base_url = (base_url or self.settings.searxng_url).rstrip("/")
        self._client = client
        self.timeout_s = timeout_s

    @traced("tool", "web search", lambda hits: [hit.model_dump() for hit in hits])
    def search(self, query: str, *, limit: int = 8) -> list[SearchResult]:
        charge_search()
        params = {"q": query, "format": "json", "language": "en"}
        url = f"{self.base_url}/search"
        if self._client is not None:
            response = self._client.get(url, params=params, timeout=self.timeout_s)
        else:
            with httpx.Client(timeout=self.timeout_s, follow_redirects=True) as client:
                response = client.get(url, params=params)
        response.raise_for_status()
        payload = response.json()
        raw_results = payload.get("results") if isinstance(payload, dict) else None
        if not isinstance(raw_results, list):
            return []
        return _rank_results(raw_results, self.settings, limit)


def search(query: str, *, limit: int = 8) -> list[SearchResult]:
    return SearxngSearch().search(query, limit=limit)


def _rank_results(raw_results: list[object], settings: Settings, limit: int) -> list[SearchResult]:
    best: dict[str, SearchResult] = {}
    for index, item in enumerate(raw_results):
        if not isinstance(item, dict):
            continue
        url = str(item.get("url") or "").strip()
        if not url:
            continue
        normalized = normalize_url(url)
        domain = domain_of(normalized)
        raw_score = item.get("score")
        base = float(raw_score) if isinstance(raw_score, int | float) else 1.0 / (index + 1)
        scored = SearchResult(
            url=normalized,
            title=str(item.get("title") or ""),
            snippet=str(item.get("content") or item.get("snippet") or ""),
            domain=domain,
            score=score_domain(domain, base, settings),
        )
        previous = best.get(normalized)
        if previous is None or scored.score > previous.score:
            best[normalized] = scored
    ranked = sorted(best.values(), key=lambda row: row.score, reverse=True)
    return ranked[:limit]
