"""Wait for the publish-profile tunnel URL used by signed media links."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path

from kural.config import Settings, get_settings
from kural.public_media_sign import tunnel_base_url

TUNNEL_MAX_AGE = timedelta(hours=6)


def tunnel_url_path(settings: Settings | None = None) -> Path:
    cfg = settings or get_settings()
    return Path(cfg.data_dir) / "tunnel" / "url"


def ensure_tunnel(settings: Settings | None = None) -> str:
    """Return the tunnel base URL if `/data/tunnel/url` exists and is at most 6 h old."""
    cfg = settings or get_settings()
    path = tunnel_url_path(cfg)
    if not path.is_file():
        raise RuntimeError(
            "Public tunnel URL is missing. Start the publish profile with `make up-publish` "
            "so /data/tunnel/url is written."
        )
    age = datetime.now(UTC) - datetime.fromtimestamp(path.stat().st_mtime, tz=UTC)
    if age > TUNNEL_MAX_AGE:
        raise RuntimeError(
            "Public tunnel URL is older than 6 hours. Restart the publish profile "
            "(`make up-publish`) so Instagram can fetch signed media."
        )
    base = tunnel_base_url()
    if not base:
        raise RuntimeError("Public tunnel URL file is empty. Restart the publish profile.")
    return base
