"""YouTube thumbnail and captions run after upload; thumbnail 403 is a warning."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from kural.publish.base import MediaFile, PublishRequest
from kural.publish.youtube import YouTubePublisher


class _Exec:
    def __init__(self, payload: Any = None, error: Exception | None = None) -> None:
        self.payload = payload if payload is not None else {}
        self.error = error

    def execute(self) -> Any:
        if self.error:
            raise self.error
        return self.payload

    def next_chunk(self) -> tuple[None, dict[str, str]]:
        return None, {"id": "vid123"}


class _Thumb403(Exception):
    def __init__(self) -> None:
        self.resp = type("R", (), {"status": 403})()
        super().__init__("403 thumbnail")


class FakeYouTube:
    def __init__(self, thumb_error: Exception | None = None) -> None:
        self.calls: list[str] = []
        self.thumb_error = thumb_error

    def videos(self) -> FakeYouTube:
        return self

    def insert(self, **kwargs: Any) -> _Exec:
        self.calls.append("videos.insert")
        return _Exec()

    def thumbnails(self) -> FakeYouTube:
        return self

    def set(self, **kwargs: Any) -> _Exec:
        self.calls.append("thumbnails.set")
        return _Exec(error=self.thumb_error)

    def captions(self) -> FakeYouTube:
        return self

    def playlistItems(self) -> FakeYouTube:
        return self


# captions.insert and playlistItems.insert share insert(); distinguish by call order via wrapper
class FakeYouTubeTracked(FakeYouTube):
    def captions(self) -> Any:
        parent = self

        class Caps:
            def insert(self, **kwargs: Any) -> _Exec:
                parent.calls.append("captions.insert")
                return _Exec()

        return Caps()

    def thumbnails(self) -> Any:
        parent = self

        class Thumbs:
            def set(self, **kwargs: Any) -> _Exec:
                parent.calls.append("thumbnails.set")
                return _Exec(error=parent.thumb_error)

        return Thumbs()

    def videos(self) -> Any:
        parent = self

        class Vids:
            def insert(self, **kwargs: Any) -> _Exec:
                parent.calls.append("videos.insert")
                return _Exec()

        return Vids()


@pytest.mark.asyncio
async def test_thumbnail_and_captions_after_upload(tmp_path: Path) -> None:
    video = tmp_path / "reel.mp4"
    video.write_bytes(b"mp4")
    thumb = tmp_path / "thumb.png"
    thumb.write_bytes(b"png")
    timeline = tmp_path / "timeline.json"
    timeline.write_text(
        '{"words":[{"word":"Hello","start":0,"end":0.4},{"word":"world","start":0.4,"end":0.9}]}',
        encoding="utf-8",
    )
    fake = FakeYouTubeTracked()
    publisher = YouTubePublisher({"token": "t"}, youtube=fake)
    req = PublishRequest(
        platform="youtube",
        format="short",
        files=[
            MediaFile(path=str(video), mime="video/mp4", role="video"),
            MediaFile(path=str(thumb), mime="image/png", role="thumb"),
        ],
        caption={"title": "Hash maps", "timeline": str(timeline)},
        idempotency_key="a:1:youtube:short",
    )
    result = await publisher.publish(req)
    assert result.status == "published"
    assert fake.calls[0] == "videos.insert"
    assert "thumbnails.set" in fake.calls
    assert "captions.insert" in fake.calls
    assert fake.calls.index("videos.insert") < fake.calls.index("thumbnails.set")
    assert fake.calls.index("videos.insert") < fake.calls.index("captions.insert")


@pytest.mark.asyncio
async def test_thumbnail_403_records_warning(tmp_path: Path) -> None:
    video = tmp_path / "reel.mp4"
    video.write_bytes(b"mp4")
    thumb = tmp_path / "thumb.png"
    thumb.write_bytes(b"png")
    fake = FakeYouTubeTracked(thumb_error=_Thumb403())
    publisher = YouTubePublisher({"token": "t"}, youtube=fake)
    req = PublishRequest(
        platform="youtube",
        format="video",
        files=[
            MediaFile(path=str(video), mime="video/mp4"),
            MediaFile(path=str(thumb), mime="image/png", role="thumbnail"),
        ],
        caption={"title": "Long form"},
        idempotency_key="a:1:youtube:video",
    )
    result = await publisher.publish(req)
    assert result.status == "published"
    assert result.warning and "403" in result.warning
