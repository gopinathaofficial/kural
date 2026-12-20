"""Engagement inbox list, drafts, approval, send, and make-idea."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from sqlalchemy import select

from kural.api.contracts import InboxItemOut
from kural.db.models import Comment
from kural.db.session import session_scope
from kural.inbox.draft import classify_heuristic, draft_reply
from kural.inbox.ideas import make_idea
from kural.inbox.send import send_reply

router = APIRouter(tags=["inbox"])


class InboxPatch(BaseModel):
    reply_draft: str | None = None
    reply_status: str | None = None


def _serialize(row: Comment) -> dict[str, Any]:
    kind = classify_heuristic(row.text)
    return {
        "id": row.id,
        "platform": row.platform,
        "post_id": row.post_id,
        "owner_post_id": row.owner_post_id or row.post_id,
        "account_id": row.account_id,
        "external_id": row.external_id,
        "author": row.author,
        "text": row.text,
        "ts": row.ts.isoformat() if row.ts else None,
        "like_count": row.like_count,
        "reply_draft": row.reply_draft,
        "reply_status": row.reply_status,
        "kind": kind,
        "make_idea": kind in {"question", "idea"},
    }


@router.post("/inbox/sync")
async def inbox_sync() -> dict[str, int]:
    from kural.inbox.sync import sync_inbox

    with session_scope() as session:
        count = await sync_inbox(session)
        return {"synced": count}


@router.get("/inbox", response_model=list[InboxItemOut])
def list_inbox(
    status: str | None = None, platform: str | None = None, kind: str | None = None
) -> list[dict[str, Any]]:
    with session_scope() as session:
        stmt = select(Comment).order_by(Comment.ts.desc().nullslast())
        if status:
            stmt = stmt.where(Comment.reply_status == status)
        if platform:
            stmt = stmt.where(Comment.platform == platform)
        rows = [_serialize(row) for row in session.scalars(stmt)]
        if kind:
            rows = [row for row in rows if row["kind"] == kind]
        return rows


@router.post("/inbox/{comment_id}/draft")
def inbox_draft(comment_id: str) -> dict[str, Any]:
    with session_scope() as session:
        row = session.get(Comment, comment_id)
        if row is None:
            raise HTTPException(404, "comment not found")
        draft = draft_reply(session, row)
        payload = _serialize(row)
        payload["kind"] = draft.kind
        return payload


@router.patch("/inbox/{comment_id}")
def inbox_patch(comment_id: str, body: InboxPatch) -> dict[str, Any]:
    with session_scope() as session:
        row = session.get(Comment, comment_id)
        if row is None:
            raise HTTPException(404, "comment not found")
        if body.reply_draft is not None:
            row.reply_draft = body.reply_draft
        if body.reply_status is not None:
            row.reply_status = body.reply_status
        session.add(row)
        session.flush()
        return _serialize(row)


@router.post("/inbox/{comment_id}/send")
async def inbox_send(comment_id: str) -> dict[str, Any]:
    with session_scope() as session:
        row = session.get(Comment, comment_id)
        if row is None:
            raise HTTPException(404, "comment not found")
        draft = row.reply_draft
        try:
            return await send_reply(session, comment_id)
        except Exception as exc:
            row.reply_status = "failed"
            row.reply_draft = draft
            session.add(row)
            raise HTTPException(400, str(exc)) from exc


@router.post("/inbox/{comment_id}/idea")
def inbox_idea(comment_id: str) -> dict[str, Any]:
    with session_scope() as session:
        row = session.get(Comment, comment_id)
        if row is None:
            raise HTTPException(404, "comment not found")
        idea = make_idea(session, row)
        return {"id": idea.id, "kind": idea.kind, "title": idea.title}
