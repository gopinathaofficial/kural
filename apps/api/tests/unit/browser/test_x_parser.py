from pathlib import Path

from kural.browser.extractors.x import parse_search_html

FIXTURE = Path(__file__).resolve().parents[2] / "fixtures" / "browser" / "x_search.html"


def test_x_parser_reads_at_least_ten_tweets_with_int_likes() -> None:
    html = FIXTURE.read_text(encoding="utf-8")
    docs = parse_search_html(html, limit=30)
    assert len(docs) >= 10
    for doc in docs:
        assert doc.source_type == "x"
        assert isinstance(doc.engagement["likes"], int)
        assert doc.engagement["likes"] > 0
        assert "/status/" in doc.url
