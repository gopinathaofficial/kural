"""Fetch pages with httpx, extract text with trafilatura, and cache on disk."""

from __future__ import annotations

import hashlib
import json
import re
import time
from pathlib import Path
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser

import httpx
import trafilatura
from pydantic import BaseModel

from kural.config import get_settings
from kural.llm.budget import charge_fetch
from kural.telemetry import traced
from kural.tools.search import normalize_url

USER_AGENT = "KuralBot/0.1 (+local research; respects robots.txt)"
TIMEOUT_S = 15.0
MAX_BYTES = 3 * 1024 * 1024
CACHE_TTL_S = 7 * 24 * 60 * 60
_TITLE = re.compile(r"<title[^>]*>(.*?)</title>", re.IGNORECASE | re.DOTALL)
SOCIAL_DOMAINS = (
    "x.com", "twitter.com", "t.co", "linkedin.com", "instagram.com", "facebook.com",
    "youtube.com", "youtu.be", "reddit.com", "redd.it", "news.ycombinator.com",
)


def _reject_social(request: httpx.Request) -> None:
    host = request.url.host.lower().rstrip(".")
    if any(host == domain or host.endswith("." + domain) for domain in SOCIAL_DOMAINS):
        raise httpx.RequestError("Social sources require explicit selection", request=request)


class FetchResult(BaseModel):
    url: str
    title: str | None = None
    text: str = ""
    from_cache: bool = False
    skipped_reason: str | None = None


class HttpFetcher:
    """One fetcher owns an HTTP client policy and a disk cache directory."""

    def __init__(
        self,
        *,
        data_dir: Path | None = None,
        client: httpx.Client | None = None,
        user_agent: str = USER_AGENT,
    ) -> None:
        self.data_dir = data_dir or get_settings().data_dir
        self.user_agent = user_agent
        self._client = client
        self._robots: dict[str, RobotFileParser | None] = {}

    def fetch(self, url: str) -> FetchResult:
        normalized = normalize_url(url)
        cached = self._read_cache(normalized)
        if cached is not None:
            return cached

        client, owned = self._client_or_new()
        try:
            if not self._allowed(client, normalized):
                return FetchResult(url=normalized, skipped_reason="robots")
            charge_fetch()
            return self._download(client, normalized)
        except httpx.HTTPError:
            return FetchResult(url=normalized, skipped_reason="http_error")
        finally:
            if owned:
                client.close()

    def _client_or_new(self) -> tuple[httpx.Client, bool]:
        if self._client is not None:
            return self._client, False
        client = httpx.Client(
            timeout=TIMEOUT_S,
            follow_redirects=True,
            event_hooks={"request": [_reject_social]},
            headers={"User-Agent": self.user_agent},
        )
        return client, True

    def _allowed(self, client: httpx.Client, url: str) -> bool:
        parsed = urlparse(url)
        origin = f"{parsed.scheme}://{parsed.netloc}"
        if origin not in self._robots:
            self._robots[origin] = self._load_robots(client, origin)
        parser = self._robots[origin]
        if parser is None:
            return True
        return bool(parser.can_fetch(self.user_agent, url))

    def _load_robots(self, client: httpx.Client, origin: str) -> RobotFileParser | None:
        try:
            response = client.get(f"{origin}/robots.txt", timeout=TIMEOUT_S)
        except httpx.HTTPError:
            return None
        if response.status_code >= 400:
            return None
        parser = RobotFileParser()
        parser.parse(response.text.splitlines())
        return parser

    def _download(self, client: httpx.Client, url: str) -> FetchResult:
        with client.stream("GET", url, timeout=TIMEOUT_S) as response:
            if response.status_code >= 400:
                return FetchResult(url=url, skipped_reason=f"http_{response.status_code}")
            length = response.headers.get("content-length")
            if length is not None and length.isdigit() and int(length) > MAX_BYTES:
                return FetchResult(url=url, skipped_reason="too_large")
            chunks: list[bytes] = []
            size = 0
            for block in response.iter_bytes():
                size += len(block)
                if size > MAX_BYTES:
                    return FetchResult(url=url, skipped_reason="too_large")
                chunks.append(block)
            html = b"".join(chunks).decode(response.encoding or "utf-8", errors="replace")

        text = trafilatura.extract(html, url=url, include_comments=False) or ""
        result = FetchResult(url=url, title=_title(html), text=text.strip(), from_cache=False)
        if result.text:
            self._write_cache(result)
        return result

    def _cache_path(self, url: str) -> Path:
        digest = hashlib.sha256(url.encode()).hexdigest()
        return self.data_dir / "cache" / "http" / digest[:2] / f"{digest}.json"

    def _read_cache(self, url: str) -> FetchResult | None:
        path = self._cache_path(url)
        if not path.is_file():
            return None
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return None
        fetched_at = payload.get("fetched_at")
        if not isinstance(fetched_at, int | float):
            return None
        if time.time() - float(fetched_at) > CACHE_TTL_S:
            return None
        return FetchResult(
            url=str(payload.get("url") or url),
            title=payload.get("title"),
            text=str(payload.get("text") or ""),
            from_cache=True,
        )

    def _write_cache(self, result: FetchResult) -> None:
        path = self._cache_path(result.url)
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "url": result.url,
            "title": result.title,
            "text": result.text,
            "fetched_at": time.time(),
        }
        path.write_text(json.dumps(payload), encoding="utf-8")


@traced("tool", "read page", lambda page: {"title": page.title, "text": page.text})
def fetch_url(url: str, *, data_dir: Path | None = None) -> FetchResult:
    return HttpFetcher(data_dir=data_dir).fetch(url)


def _title(html: str) -> str | None:
    match = _TITLE.search(html)
    if match is None:
        return None
    title = re.sub(r"\s+", " ", match.group(1)).strip()
    return title or None
