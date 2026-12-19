from datetime import UTC, datetime, timedelta

from kural.connectors.base import SourceDoc
from kural.connectors.scoring import combined_score, engagement_score, recency_score


def test_engagement_and_combined_score_bounds() -> None:
    doc = SourceDoc(
        source_type="reddit",
        external_id="1",
        url="https://www.reddit.com/r/test/1",
        title="hello",
        engagement={"score": 412, "comments": 88},
        published_at=datetime.now(UTC) - timedelta(days=2),
    )
    assert 0 <= engagement_score(doc) <= 1
    assert 0 <= combined_score(doc) <= 1
    assert recency_score(datetime.now(UTC) - timedelta(days=30)) < recency_score(datetime.now(UTC))
