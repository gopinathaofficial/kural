"""M7 dry-run dispatch races and lost-acceptance reconciliation. No live posts."""

from __future__ import annotations

import asyncio
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from threading import Barrier

from kural.db import session as db
from kural.db.models import PostRow
from kural.publish import service as publishing
from kural.publish.dry_run import DryRunPublisher
from tests.unit.test_studio_creation import studio as studio


class RecordingPublisher(DryRunPublisher):
    def __init__(self, platform: str, recorder: dict[str, int], lose_first: bool) -> None:
        super().__init__(platform)
        self.recorder = recorder
        self.lose_first = lose_first

    async def lookup(self, idempotency_key: str):
        self.recorder["lookups"] = self.recorder.get("lookups", 0) + 1
        return await super().lookup(idempotency_key)

    async def publish(self, req, thumb_path=None, captions=None, schedule=None):
        result = await super().publish(req, thumb_path, captions, schedule)
        self.recorder["publishes"] = self.recorder.get("publishes", 0) + 1
        if self.lose_first and self.recorder["publishes"] == 1:
            raise TimeoutError("provider accepted the dry run, then the response was lost")
        return result


def _due_post() -> str:
    when = datetime.now(UTC) - timedelta(minutes=1)
    with db.session_scope() as session:
        session.add(
            PostRow(
                id="post-m7",
                render_id="asset:carousel",
                platform="instagram",
                status="dry_run_scheduled",
                scheduled_at=when,
                asset_id="asset",
                asset_version=2,
                format="carousel",
                caption={"caption": "frozen v2"},
                snapshot={
                    "asset_id": "asset",
                    "asset_version_id": "ver-2",
                    "version": 2,
                    "files": [
                        {"path": "posts/a/slide-01.png", "kind": "png", "sha256": "aaa"},
                        {"path": "posts/a/slide-02.png", "kind": "png", "sha256": "bbb"},
                    ],
                    "caption": {"caption": "frozen v2"},
                    "format": "carousel",
                    "mode": "dry_run",
                    "account_id": "ig-dry",
                },
                mode="dry_run",
                account_id="ig-dry",
            )
        )
    return "post-m7"


def _install(monkeypatch, recorder: dict[str, int], lose_first: bool = False) -> None:
    monkeypatch.setattr(
        publishing,
        "publisher_for",
        lambda _session, platform, _settings=None: RecordingPublisher(
            platform, recorder, lose_first
        ),
    )


def test_m7_two_workers_cannot_double_dispatch(studio, monkeypatch):
    del studio
    recorder: dict[str, int] = {}
    _install(monkeypatch, recorder)
    post_id = _due_post()
    barrier = Barrier(2)

    def dispatch(_worker: int) -> int:
        barrier.wait(timeout=5)
        with db.session_scope() as session:
            return asyncio.run(publishing.publish_due(session))

    with ThreadPoolExecutor(2) as pool:
        counts = list(pool.map(dispatch, (1, 2)))
    assert sum(counts) == 1
    assert recorder.get("publishes") == 1
    with db.session_scope() as session:
        row = session.get(PostRow, post_id)
        assert row is not None
        assert row.status == "dry_run_published"
        assert row.mode == "dry_run"
        assert row.outcome == "accepted"
        assert row.asset_version == 2
        assert row.snapshot["version"] == 2
        assert row.snapshot["files"][0]["sha256"] == "aaa"
        assert row.account_id == "ig-dry"


def test_m7_lost_acceptance_is_reconciled_not_retried(studio, monkeypatch):
    del studio
    recorder: dict[str, int] = {}
    _install(monkeypatch, recorder, lose_first=True)
    post_id = _due_post()
    with db.session_scope() as session:
        assert asyncio.run(publishing.publish_due(session)) == 0
        row = session.get(PostRow, post_id)
        assert row is not None
        assert row.status == "needs_reconciliation"
        assert row.outcome == "unknown"
        assert recorder.get("publishes") == 1
    with db.session_scope() as session:
        asyncio.run(publishing.publish_due(session))
        row = session.get(PostRow, post_id)
        assert row is not None
        assert row.status == "dry_run_published"
        assert row.outcome == "accepted"
        assert row.external_id
        assert row.mode == "dry_run"
        assert recorder.get("publishes") == 1
        assert recorder.get("lookups", 0) >= 1
        assert row.snapshot["files"][1]["sha256"] == "bbb"
