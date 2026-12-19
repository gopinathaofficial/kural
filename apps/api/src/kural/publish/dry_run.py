"""Publisher that records success without calling social APIs."""

from __future__ import annotations

import json
from datetime import datetime
from typing import Any, ClassVar

from ulid import ULID

from kural.publish.base import PostResult, PublishRequest


class DryRunPublisher:
    supported_formats: ClassVar[set[str]] = {
        "reel",
        "short",
        "video",
        "image",
        "carousel",
        "story",
        "thread",
        "text",
        "document",
    }

    def __init__(self, platform: str) -> None:
        self.platform = platform

    async def publish(
        self,
        req: PublishRequest | str,
        thumb_path: str | None = None,
        captions: dict[str, Any] | None = None,
        schedule: datetime | None = None,
    ) -> PostResult:
        if isinstance(req, PublishRequest):
            payload = req.model_dump(mode="json")
            suffix = "scheduled" if req.schedule_at is not None else "published"
            external_id = f"dry-{ULID()}"
            return PostResult(
                platform=self.platform,
                status=f"dry_run_{suffix}",
                external_id=external_id,
                url=f"dry-run://{self.platform}/{external_id}",
                dry_run=True,
                raw={"request": payload, "caption": req.caption},
            )
        video_path = req
        suffix = "scheduled" if schedule is not None else "published"
        del thumb_path, captions
        return PostResult(
            platform=self.platform,
            status=f"dry_run_{suffix}",
            external_id=f"dry-{self.platform}",
            url=f"dry-run://{self.platform}/{video_path}",
            dry_run=True,
            raw={"video_path": video_path, "recorded": json.dumps({"platform": self.platform})},
        )

    async def delete(self, external_id: str) -> None:
        del external_id
