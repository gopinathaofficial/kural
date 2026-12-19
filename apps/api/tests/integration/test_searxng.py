"""Optional live SearXNG check. Skipped unless pytest is run with ``-m network``."""

from __future__ import annotations

import os
from pathlib import Path

import httpx
import pytest

from kural.tools.fetch import HttpFetcher
from kural.tools.search import SearxngSearch


def _searx_base() -> str | None:
    configured = os.environ.get("SEARXNG_URL", "http://localhost:8080").rstrip("/")
    candidates = [configured]
    if "://searxng" in configured:
        candidates.append("http://localhost:8080")
    for base in candidates:
        try:
            response = httpx.get(f"{base}/healthz", timeout=2.0)
        except httpx.HTTPError:
            continue
        if response.status_code == 200:
            return base
    return None


@pytest.mark.network
def test_hash_map_search_returns_domains_and_extractable_pages(tmp_path: Path) -> None:
    base = _searx_base()
    if base is None:
        pytest.skip("SearXNG is not reachable")

    results = SearxngSearch(base).search("how does a hash map handle collisions", limit=12)
    domains = {row.domain for row in results}
    assert len(domains) >= 5

    fetcher = HttpFetcher(data_dir=tmp_path)
    long_pages = 0
    for row in results:
        page = fetcher.fetch(row.url)
        if len(page.text) > 500:
            long_pages += 1
        if long_pages >= 3:
            break
    assert long_pages >= 3
