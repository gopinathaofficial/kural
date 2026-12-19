"""Publisher that records success without calling YouTube or Instagram."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from kural.publish.base import PostResult


class DryRunPublisher:
    def __init__(self, platform: str) -> None:
        self.platform = platform

    async def publish(
        self,
        video_path: str,
        thumb_path: str | None,
        captions: dict[str, Any],
        schedule: datetime | None,
    ) -> PostResult:
        suffix = "scheduled" if schedule is not None else "published"
        return PostResult(
            platform=self.platform,
            status=f"dry_run_{suffix}",
            external_id=f"dry-{self.platform}",
            url=f"dry-run://{self.platform}/{video_path}",
            dry_run=True,
        )
