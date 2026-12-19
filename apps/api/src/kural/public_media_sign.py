"""Sign media paths for the public-media service and read the tunnel URL."""

from __future__ import annotations

from pathlib import Path

from itsdangerous import URLSafeTimedSerializer

from kural.config import get_settings

SALT = "media"
MAX_AGE_S = 900


def _secret() -> str:
    settings = get_settings()
    value = settings.public_media_secret.get_secret_value().strip()
    return value or "kural-dev-public-media"


def serializer() -> URLSafeTimedSerializer:
    return URLSafeTimedSerializer(_secret(), salt=SALT)


def tunnel_base_url() -> str | None:
    path = Path(get_settings().data_dir) / "tunnel" / "url"
    if not path.is_file():
        return None
    text = path.read_text(encoding="utf-8").strip()
    return text or None


def sign_media_path(rel_path: str) -> str:
    token = serializer().dumps(rel_path)
    base = tunnel_base_url() or "http://public-media:8090"
    return f"{base.rstrip('/')}/public/{token}"
