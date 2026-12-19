"""Write a browser_audit row for every navigation."""

from __future__ import annotations

from datetime import UTC, datetime

from ulid import ULID

from kural.db.models import BrowserAudit
from kural.db.session import session_scope


def record_audit(*, site: str, action: str, url: str, ok: bool, ms: int) -> None:
    try:
        with session_scope() as session:
            session.add(
                BrowserAudit(
                    id=str(ULID()),
                    site=site,
                    action=action,
                    url=url,
                    ok=ok,
                    ms=ms,
                    ts=datetime.now(UTC),
                )
            )
    except Exception:
        return
