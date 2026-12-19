"""Dry-run publishing makes no HTTP calls; retries stay idempotent."""

from __future__ import annotations

import uuid
from pathlib import Path

import pytest
import respx
from sqlalchemy.orm import Session

from kural.db.models import RenderRow, Run, ScriptRow
from kural.publish.dry_run import DryRunPublisher
from kural.publish.service import publish_render


@pytest.mark.asyncio
@respx.mock
async def test_dry_run_makes_zero_external_calls() -> None:
    publisher = DryRunPublisher("youtube")
    result = await publisher.publish("/tmp/reel.mp4", None, {}, None)
    assert result.dry_run is True
    assert respx.calls.call_count == 0


@pytest.mark.db
@pytest.mark.asyncio
async def test_retry_publish_does_not_duplicate(db_session: Session, tmp_path: Path) -> None:
    run_id = uuid.uuid4().hex[:12]
    script_id = uuid.uuid4().hex[:12]
    render_id = uuid.uuid4().hex[:12]
    mp4 = tmp_path / "reel.mp4"
    mp4.write_bytes(b"fake")
    db_session.add(Run(id=run_id, topic="hash map", brief={"topic": "hash map"}, status="done"))
    db_session.add(
        ScriptRow(
            id=script_id,
            run_id=run_id,
            version=1,
            reel_doc={"meta": {}, "scenes": []},
            captions={},
            approved=True,
        )
    )
    db_session.add(
        RenderRow(
            id=render_id,
            script_id=script_id,
            status="done",
            progress=1.0,
            mp4_path=str(mp4),
            qa={"passed": True, "checks": []},
        )
    )
    db_session.commit()
    render = db_session.get(RenderRow, render_id)
    assert render is not None
    first = await publish_render(db_session, render, ["youtube", "instagram"])
    second = await publish_render(db_session, render, ["youtube", "instagram"])
    db_session.commit()
    assert len(first) == 2
    assert {row.id for row in first} == {row.id for row in second}
