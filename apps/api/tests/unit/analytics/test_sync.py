"""Fixture metrics are stored on a post_metrics-like row."""

from __future__ import annotations

from typing import Any

import pytest

from kural.analytics.sync import sync_metrics
from kural.db.models import PostRow


class FakeSession:
    def __init__(self) -> None:
        self.rows: list[Any] = []

    def add(self, row: Any) -> None:
        self.rows.append(row)

    def flush(self) -> None:
        return None


@pytest.mark.asyncio
async def test_fixture_metrics_stored() -> None:
    session = FakeSession()
    post = PostRow(
        id="post1", render_id="r1", platform="instagram", status="published", format="reel"
    )
    metric = await sync_metrics(
        session,  # type: ignore[arg-type]
        post,
        fixtures={"views": 120, "reach": 90, "likes": 11, "comments": 3, "shares": 2, "saved": 4},
    )
    assert metric.views == 120
    assert metric.reach == 90
    assert metric.saves == 4
    assert session.rows
