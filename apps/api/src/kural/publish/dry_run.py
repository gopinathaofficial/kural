"""Publisher that records success without calling social APIs."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime
from pathlib import Path
from typing import Any, ClassVar

from ulid import ULID

from kural.config import get_settings
from kural.publish.base import PostResult, PublishRequest

_MEMORY: dict[str, dict[str, Any]] = {}


def _ledger_path(key: str) -> Path | None:
    digest = hashlib.sha256(key.encode()).hexdigest()
    folder = Path(get_settings().data_dir) / "dry-run"
    try:
        folder.mkdir(parents=True, exist_ok=True)
    except OSError:
        return None
    return folder / f"{digest}.json"


def _result_from_payload(payload: dict[str, Any]) -> PostResult:
    return PostResult(
        platform=str(payload.get("platform") or ""),
        status=str(payload.get("status") or "dry_run_published"),
        external_id=payload.get("external_id"),
        url=payload.get("url"),
        dry_run=True,
        raw=dict(payload.get("raw") or {}),
    )


def lookup_dry_run(key: str) -> PostResult | None:
    cached = _MEMORY.get(key)
    if cached is not None:
        return _result_from_payload(cached)
    path = _ledger_path(key)
    if path is None or not path.is_file():
        return None
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        return None
    _MEMORY[key] = payload
    return _result_from_payload(payload)


def record_dry_run(key: str, result: PostResult) -> PostResult:
    payload = {
        "platform": result.platform,
        "status": result.status,
        "external_id": result.external_id,
        "url": result.url,
        "raw": result.raw,
    }
    _MEMORY[key] = payload
    path = _ledger_path(key)
    if path is not None:
        path.write_text(json.dumps(payload), encoding="utf-8")
    return result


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

    async def lookup(self, idempotency_key: str) -> PostResult | None:
        return lookup_dry_run(idempotency_key)

    async def publish(
        self,
        req: PublishRequest | str,
        thumb_path: str | None = None,
        captions: dict[str, Any] | None = None,
        schedule: datetime | None = None,
    ) -> PostResult:
        if isinstance(req, PublishRequest):
            existing = lookup_dry_run(req.idempotency_key)
            if existing is not None:
                return existing
            payload = req.model_dump(mode="json")
            suffix = "scheduled" if req.schedule_at is not None else "published"
            external_id = f"dry-{ULID()}"
            result = PostResult(
                platform=self.platform,
                status=f"dry_run_{suffix}",
                external_id=external_id,
                url=f"dry-run://{self.platform}/{external_id}",
                dry_run=True,
                raw={"request": payload, "caption": req.caption},
            )
            return record_dry_run(req.idempotency_key, result)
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
