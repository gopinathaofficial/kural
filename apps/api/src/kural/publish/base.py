"""Publisher protocol and result type."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any, Protocol


@dataclass
class PostResult:
    platform: str
    status: str
    external_id: str | None = None
    url: str | None = None
    error: str | None = None
    dry_run: bool = False


class Publisher(Protocol):
    platform: str

    async def publish(
        self,
        video_path: str,
        thumb_path: str | None,
        captions: dict[str, Any],
        schedule: datetime | None,
    ) -> PostResult: ...
