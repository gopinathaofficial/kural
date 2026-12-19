"""LinkedIn image, document, and video sequences plus x-restli-id."""

from __future__ import annotations

from pathlib import Path

import httpx
import pytest
import respx

from kural.config import get_settings
from kural.publish.base import MediaFile, PublishRequest
from kural.publish.linkedin import LinkedInPublisher


def _publisher() -> LinkedInPublisher:
    return LinkedInPublisher("token", "urn:li:person:abc")


@pytest.mark.asyncio
@respx.mock
async def test_image_document_video_sequences(tmp_path: Path) -> None:
    image = tmp_path / "slide-01.png"
    image.write_bytes(b"png")
    pdf = tmp_path / "deck.pdf"
    pdf.write_bytes(b"%PDF")
    video = tmp_path / "reel.mp4"
    video.write_bytes(b"mp4-bytes")
    seen_headers: list[dict[str, str]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen_headers.append({k.lower(): v for k, v in request.headers.items()})
        url = str(request.url)
        if "images?action=initializeUpload" in url:
            return httpx.Response(
                200,
                json={
                    "value": {
                        "uploadUrl": "https://upload.linkedin.test/image",
                        "image": "urn:li:image:1",
                    }
                },
            )
        if "documents?action=initializeUpload" in url:
            return httpx.Response(
                200,
                json={
                    "value": {
                        "uploadUrl": "https://upload.linkedin.test/doc",
                        "document": "urn:li:document:1",
                    }
                },
            )
        if "videos?action=initializeUpload" in url:
            return httpx.Response(
                200,
                json={
                    "value": {
                        "video": "urn:li:video:1",
                        "uploadInstructions": [
                            {
                                "uploadUrl": "https://upload.linkedin.test/video",
                                "firstByte": 0,
                                "lastByte": 8,
                            }
                        ],
                    }
                },
            )
        if "videos?action=finalizeUpload" in url:
            return httpx.Response(200, json={"value": {}})
        if request.method == "PUT":
            return httpx.Response(201, headers={"ETag": '"etag-1"'})
        if url.rstrip("/").endswith("/rest/posts"):
            return httpx.Response(201, headers={"x-restli-id": "urn:li:share:99"}, json={})
        return httpx.Response(200, json={})

    respx.route().mock(side_effect=handler)
    publisher = _publisher()
    image_result = await publisher.publish(
        PublishRequest(
            platform="linkedin",
            format="image",
            files=[MediaFile(path=str(image), mime="image/png", alt="slide")],
            caption={"text": "image post"},
            idempotency_key="a:1:linkedin:image",
        )
    )
    doc_result = await publisher.publish(
        PublishRequest(
            platform="linkedin",
            format="document",
            files=[MediaFile(path=str(pdf), mime="application/pdf")],
            caption={"text": "doc", "title": "Deck"},
            idempotency_key="a:1:linkedin:document",
        )
    )
    video_result = await publisher.publish(
        PublishRequest(
            platform="linkedin",
            format="video",
            files=[MediaFile(path=str(video), mime="video/mp4")],
            caption={"text": "video", "title": "Reel"},
            idempotency_key="a:1:linkedin:video",
        )
    )
    assert image_result.external_id == "urn:li:share:99"
    assert doc_result.status == "published"
    assert video_result.status == "published"
    version = get_settings().linkedin_api_version
    api_headers = [item for item in seen_headers if "linkedin-version" in item]
    assert api_headers
    assert all(item.get("linkedin-version") == version for item in api_headers)
    assert all(item.get("x-restli-protocol-version") == "2.0.0" for item in api_headers)
    assert all(item.get("authorization") == "Bearer token" for item in api_headers)
