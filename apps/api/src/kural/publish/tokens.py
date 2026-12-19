"""Load and store encrypted OAuth tokens."""

from __future__ import annotations

import json
from typing import Any

from sqlalchemy.orm import Session

from kural.crypto import decrypt_blob, encrypt_blob
from kural.db.models import OAuthToken


def save_token(session: Session, platform: str, payload: dict[str, Any]) -> None:
    blob = encrypt_blob(json.dumps(payload).encode())
    row = session.get(OAuthToken, platform)
    if row is None:
        session.add(OAuthToken(platform=platform, blob=blob))
    else:
        row.blob = blob
        session.add(row)


def load_token(session: Session, platform: str) -> dict[str, Any] | None:
    row = session.get(OAuthToken, platform)
    if row is None:
        return None
    payload = json.loads(decrypt_blob(row.blob).decode())
    return payload if isinstance(payload, dict) else None


def has_token(session: Session, platform: str) -> bool:
    return session.get(OAuthToken, platform) is not None
