"""Fernet helpers for OAuth token blobs."""

from __future__ import annotations

from pathlib import Path

from cryptography.fernet import Fernet, InvalidToken

from kural.config import Settings, get_settings


def fernet_for(settings: Settings | None = None) -> Fernet:
    cfg = settings or get_settings()
    raw = cfg.fernet_key.get_secret_value().strip()
    if raw:
        return Fernet(raw.encode() if isinstance(raw, str) else raw)
    path = Path(cfg.data_dir) / ".fernet_key"
    if path.is_file():
        return Fernet(path.read_bytes().strip())
    key = Fernet.generate_key()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(key)
    return Fernet(key)


def encrypt_blob(payload: bytes, settings: Settings | None = None) -> bytes:
    return fernet_for(settings).encrypt(payload)


def decrypt_blob(blob: bytes, settings: Settings | None = None) -> bytes:
    try:
        return fernet_for(settings).decrypt(blob)
    except InvalidToken as exc:
        raise ValueError("could not decrypt stored token") from exc
