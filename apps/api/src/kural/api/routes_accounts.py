"""Platform account list and disconnect."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException

from kural.api.contracts import AccountOut
from kural.db.session import session_scope
from kural.publish.accounts import disconnect, list_accounts

router = APIRouter(tags=["accounts"])


@router.get("/accounts", response_model=list[AccountOut])
def accounts() -> list[dict[str, Any]]:
    with session_scope() as session:
        return list_accounts(session)


@router.delete("/accounts/{platform}")
def delete_account(platform: str) -> dict[str, str]:
    if platform not in {"instagram", "youtube", "x", "linkedin"}:
        raise HTTPException(404, "unknown platform")
    with session_scope() as session:
        disconnect(session, platform)
    return {"status": "disconnected", "platform": platform}
