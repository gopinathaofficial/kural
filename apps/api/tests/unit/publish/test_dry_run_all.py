"""Dry-run a full asset pack to four platforms with zero external HTTP."""

from __future__ import annotations

import pytest
import respx

from kural.publish.base import MediaFile, PublishRequest
from kural.publish.dry_run import DryRunPublisher

PACK = [
    ("instagram", "reel"),
    ("instagram", "carousel"),
    ("instagram", "image"),
    ("x", "thread"),
    ("linkedin", "text"),
    ("linkedin", "document"),
    ("youtube", "video"),
    ("youtube", "short"),
]


@pytest.mark.asyncio
@respx.mock
async def test_dry_run_full_pack_zero_external_calls() -> None:
    posts = []
    for platform, fmt in PACK:
        publisher = DryRunPublisher(platform)
        req = PublishRequest(
            platform=platform,  # type: ignore[arg-type]
            format=fmt,  # type: ignore[arg-type]
            files=[MediaFile(path="/tmp/slide-01.png", mime="image/png")],
            caption={"caption": fmt, "text": fmt, "title": fmt},
            idempotency_key=f"asset:1:{platform}:{fmt}",
        )
        result = await publisher.publish(req)
        posts.append(result)
        assert result.dry_run is True
        assert result.external_id and result.external_id.startswith("dry-")
        raw = result.raw.get("request") or {}
        assert raw.get("idempotency_key") == req.idempotency_key
    assert len(posts) == 8
    assert respx.calls.call_count == 0
