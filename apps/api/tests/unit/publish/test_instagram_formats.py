"""Instagram image, carousel, and story call sequences."""

from __future__ import annotations

import json
from pathlib import Path

import httpx
import pytest
import respx

from kural.publish.base import MediaFile, PublishRequest
from kural.publish.instagram import GRAPH, InstagramPublisher

FIXTURES = Path(__file__).resolve().parents[2] / "fixtures" / "publish"


def _req(fmt: str, files: list[MediaFile]) -> PublishRequest:
    return PublishRequest(
        platform="instagram",
        format=fmt,  # type: ignore[arg-type]
        files=files,
        caption={"caption": "CAP theorem in one picture"},
        idempotency_key=f"asset:1:instagram:{fmt}",
    )


def _record(route_name: str, recorded: list[dict[str, object]]):
    def _side_effect(request: httpx.Request) -> httpx.Response:
        recorded.append(
            {
                "method": request.method,
                "path": request.url.path,
                "params": dict(request.url.params),
            }
        )
        if request.url.path.endswith("/media_publish"):
            return httpx.Response(200, json={"id": "media-published"})
        if request.method == "GET":
            return httpx.Response(200, json={"status_code": "FINISHED"})
        return httpx.Response(200, json={"id": f"container-{len(recorded)}"})

    del route_name
    return _side_effect


@pytest.mark.asyncio
@respx.mock
async def test_image_carousel_story_match_recorded_sequence(tmp_path: Path) -> None:
    recorded: list[dict[str, object]] = []
    respx.route(host="graph.facebook.com").mock(side_effect=_record("ig", recorded))
    png = tmp_path / "slide-01.png"
    png.write_bytes(b"png")
    publisher = InstagramPublisher("token", "ig-user", poll_interval=0, require_tunnel=False)
    image = await publisher.publish(
        _req("image", [MediaFile(path=str(png), mime="image/png", alt="alt")])
    )
    assert image.status == "published"
    carousel_files = [
        MediaFile(path=str(png), mime="image/png", alt=f"slide {i}") for i in range(3)
    ]
    carousel = await publisher.publish(_req("carousel", carousel_files))
    assert carousel.status == "published"
    story = await publisher.publish(_req("story", [MediaFile(path=str(png), mime="image/png")]))
    assert story.status == "published"

    expected = json.loads((FIXTURES / "instagram_image.json").read_text(encoding="utf-8"))
    image_calls = [call for call in recorded[:3]]
    assert [call["method"] for call in image_calls] == [item["method"] for item in expected]
    assert any("media_publish" in str(call["path"]) for call in recorded)
    carousel_creates = [
        call
        for call in recorded
        if call["method"] == "POST" and str(call["path"]).endswith("/media")
    ]
    assert len(carousel_creates) >= 4
    story_params = [
        call["params"]
        for call in recorded
        if isinstance(call["params"], dict) and call["params"].get("media_type") == "STORIES"
    ]
    assert story_params
    assert GRAPH.endswith("/v21.0")


@pytest.mark.asyncio
@respx.mock
async def test_carousel_rejects_eleven_items(tmp_path: Path) -> None:
    png = tmp_path / "slide.png"
    png.write_bytes(b"png")
    publisher = InstagramPublisher("token", "ig-user", poll_interval=0, require_tunnel=False)
    files = [MediaFile(path=str(png), mime="image/png") for _ in range(11)]
    result = await publisher.publish(_req("carousel", files))
    assert result.status == "failed"
    assert "2-10" in (result.error or "")
    assert respx.calls.call_count == 0
