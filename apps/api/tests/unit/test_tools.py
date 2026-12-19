from pathlib import Path

import httpx
import pytest
import respx

from kural.config import Settings
from kural.tools.fetch import HttpFetcher
from kural.tools.rank import chunk_text, rank_chunks
from kural.tools.search import SearxngSearch, normalize_url

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "article.html"


def test_normalize_url_strips_tracking_and_trailing_slash() -> None:
    raw = "HTTPS://WWW.Example.COM/docs/hash/?utm_source=news&b=2&a=1#frag"
    assert normalize_url(raw) == "https://example.com/docs/hash?b=2&a=1"


@respx.mock
def test_search_dedupes_and_ranks_allow_list_above_farms() -> None:
    settings = Settings(_env_file=None)  # type: ignore[call-arg]
    payload = {
        "results": [
            {
                "url": "https://www.geeksforgeeks.org/hashing/?utm_campaign=x",
                "title": "farm",
                "content": "collisions",
                "score": 1.0,
            },
            {
                "url": "https://developer.mozilla.org/en-US/docs/Glossary/Hash",
                "title": "MDN hash",
                "content": "hash glossary",
                "score": 0.4,
            },
            {
                "url": "https://developer.mozilla.org/en-US/docs/Glossary/Hash/",
                "title": "MDN hash duplicate",
                "content": "hash glossary",
                "score": 0.3,
            },
        ]
    }
    respx.get("http://searx.test/search").mock(return_value=httpx.Response(200, json=payload))
    results = SearxngSearch("http://searx.test", settings=settings).search("hash map", limit=8)
    assert len(results) == 2
    assert results[0].domain == "developer.mozilla.org"
    assert results[1].domain == "geeksforgeeks.org"
    assert results[0].score > results[1].score


@respx.mock
def test_fetch_extracts_fixture_and_cache_hit_skips_http(tmp_path: Path) -> None:
    html = FIXTURE.read_text(encoding="utf-8")
    respx.get("https://example.com/robots.txt").mock(return_value=httpx.Response(404))
    page = respx.get("https://example.com/hash").mock(
        return_value=httpx.Response(200, text=html, headers={"content-type": "text/html"})
    )
    fetcher = HttpFetcher(data_dir=tmp_path)
    first = fetcher.fetch("https://example.com/hash")
    second = fetcher.fetch("https://example.com/hash")
    assert first.from_cache is False
    assert "collision" in first.text.lower()
    assert first.title == "Hash map collisions"
    assert second.from_cache is True
    assert second.text == first.text
    assert page.call_count == 1


@respx.mock
def test_fetch_skips_when_robots_disallow(tmp_path: Path) -> None:
    respx.get("https://example.com/robots.txt").mock(
        return_value=httpx.Response(200, text="User-agent: *\nDisallow: /\n")
    )
    page = respx.get("https://example.com/secret").mock(
        return_value=httpx.Response(200, text="<html><body>nope</body></html>")
    )
    result = HttpFetcher(data_dir=tmp_path).fetch("https://example.com/secret")
    assert result.skipped_reason == "robots"
    assert result.text == ""
    assert page.call_count == 0


def test_rank_prefers_chunk_that_matches_the_query() -> None:
    chunks = chunk_text(
        " ".join(["alpha"] * 20 + ["collision", "bucket", "hash"] * 5 + ["omega"] * 20),
        size=20,
        overlap=0,
    )
    ranked = rank_chunks("hash collision bucket", chunks, k=1)
    assert ranked
    assert "collision" in ranked[0].text


def test_chunk_text_covers_the_tail() -> None:
    text = " ".join(f"w{i}" for i in range(25))
    chunks = chunk_text(text, size=10, overlap=2)
    assert chunks[0].startswith("w0")
    assert "w24" in chunks[-1]
    assert len(chunks) >= 3


@pytest.mark.parametrize("bad", ["", "   "])
def test_chunk_text_empty(bad: str) -> None:
    assert chunk_text(bad) == []
