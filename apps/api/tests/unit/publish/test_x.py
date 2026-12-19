"""X PKCE, media upload, threads, retry, and quota."""

from __future__ import annotations

import base64
import hashlib
from pathlib import Path

import httpx
import pytest
import respx

from kural.publish.base import MediaFile, PublishRequest
from kural.publish.x import (
    X_MEDIA_APPEND,
    X_MEDIA_FINALIZE,
    X_MEDIA_INIT,
    X_TWEETS,
    XPublisher,
    pkce_pair,
)


def test_pkce_s256() -> None:
    verifier, challenge = pkce_pair()
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    expected = base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")
    assert challenge == expected
    assert 43 <= len(verifier) <= 128


@pytest.mark.asyncio
@respx.mock
async def test_media_upload_sequence(tmp_path: Path) -> None:
    image = tmp_path / "card.png"
    image.write_bytes(b"png-bytes")
    calls: list[str] = []

    def record(request: httpx.Request) -> httpx.Response:
        calls.append(f"{request.method} {request.url.path}")
        if request.url.path.endswith("/initialize"):
            return httpx.Response(200, json={"data": {"id": "m1"}})
        if request.url.path.endswith("/finalize"):
            return httpx.Response(200, json={"data": {"id": "m1"}})
        if request.url.path.endswith("/tweets"):
            return httpx.Response(200, json={"data": {"id": "t1"}})
        return httpx.Response(200, json={"data": {"id": "m1"}})

    respx.route(host="api.x.com").mock(side_effect=record)
    publisher = XPublisher("token")
    req = PublishRequest(
        platform="x",
        format="image",
        files=[MediaFile(path=str(image), mime="image/png", alt="card")],
        caption={"text": "hello"},
        idempotency_key="a:1:x:image",
    )
    result = await publisher.publish(req)
    assert result.status == "published"
    assert any(path.endswith("/media/upload/initialize") for path in calls)
    assert any("/append" in path for path in calls)
    assert any(path.endswith("/finalize") for path in calls)
    assert X_MEDIA_INIT.endswith("/initialize")
    assert "{media_id}" in X_MEDIA_APPEND
    assert X_MEDIA_FINALIZE.endswith("/finalize")
    assert X_TWEETS.endswith("/tweets")


@pytest.mark.asyncio
@respx.mock
async def test_thread_of_four_and_retry_from_failure() -> None:
    posted: list[dict[str, object]] = []
    fail_once = {"armed": True}

    def record(request: httpx.Request) -> httpx.Response:
        body = request.content.decode() if request.content else "{}"
        import json

        payload = json.loads(body) if body else {}
        if fail_once["armed"] and len(posted) == 2:
            fail_once["armed"] = False
            return httpx.Response(500, json={"detail": "boom"})
        tweet_id = f"t{len(posted) + 1}"
        posted.append(payload)
        return httpx.Response(200, json={"data": {"id": tweet_id}})

    respx.post("https://api.x.com/2/tweets").mock(side_effect=record)
    publisher = XPublisher("token")
    req = PublishRequest(
        platform="x",
        format="thread",
        files=[],
        caption={"items": ["one", "two", "three", "four"]},
        idempotency_key="a:1:x:thread",
    )
    first = await publisher.publish(req)
    assert first.status == "failed"
    assert publisher.posted_ids[0] == "t1"
    assert publisher.posted_ids[1] == "t2"
    retry = await publisher.publish(req)
    assert retry.status == "published"
    assert retry.external_ids == ["t1", "t2", "t3", "t4"]
    assert posted[2]["reply"]["in_reply_to_tweet_id"] == "t2"
    assert posted[3]["reply"]["in_reply_to_tweet_id"] == "t3"
    assert len(posted) == 4


@pytest.mark.asyncio
async def test_quota_enforced() -> None:
    class FakeSession:
        def scalars(self, stmt: object) -> FakeSession:
            return self

        def all(self) -> list[object]:
            row = type("P", (), {"status": "published", "scheduled_at": None, "platform": "x"})()
            return [row] * 2

    publisher = XPublisher("token", session=FakeSession(), monthly_limit=2)  # type: ignore[arg-type]
    req = PublishRequest(
        platform="x",
        format="text",
        files=[],
        caption={"text": "nope"},
        idempotency_key="a:1:x:text",
    )
    result = await publisher.publish(req)
    assert result.status == "failed"
    assert "quota" in (result.error or "").lower()
