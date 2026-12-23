"""Who did what. Rows are only ever added; the database refuses edits and deletes."""

from __future__ import annotations

import logging
from typing import Any

from sqlalchemy import insert
from ulid import ULID

from kural.telemetry.redact import redact
from kural.telemetry.trace import actor, trace_id

log = logging.getLogger("kural.audit")


def audit(
    action: str,
    target: str = "",
    *,
    outcome: str = "ok",
    detail: dict[str, Any] | None = None,
    by: str | None = None,
) -> None:
    from kural.db.models import AuditEvent
    from kural.db.session import get_engine

    row = {
        "id": str(ULID()),
        "trace_id": trace_id(),
        "actor": by or actor(),
        "action": action[:200],
        "target": target[:500],
        "outcome": outcome[:32],
        "detail": redact(detail or {}),
    }
    try:
        with get_engine().begin() as conn:
            conn.execute(insert(AuditEvent), [row])
    except Exception:
        log.exception("AUDIT ROW NOT SAVED %s", {**row, "detail": "omitted"})
