from pathlib import Path

from kural.connectors.rss import parse_rss
from kural.connectors.scoring import recency_score

FIXTURE = Path(__file__).resolve().parents[2] / "fixtures" / "connectors" / "rss"


def test_rss_parse_and_recency() -> None:
    xml = (FIXTURE / "sample.xml").read_text(encoding="utf-8")
    docs = parse_rss(xml, "https://github.blog/feed/")
    assert docs[0].source_type == "rss"
    assert "vector search" in docs[0].title.lower()
    assert docs[0].published_at is not None
    assert recency_score(docs[0].published_at) > 0
