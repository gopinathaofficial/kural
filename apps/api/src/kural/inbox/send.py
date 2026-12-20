"""Send an approved comment reply. Requires reply_status=approved."""

from __future__ import annotations

from typing import Any

import httpx
from sqlalchemy.orm import Session

from kural.config import Settings, get_settings
from kural.db.models import Comment, PostRow
from kural.publish.accounts import account_token
from kural.publish.instagram import GRAPH
from kural.publish.x import X_TWEETS


async def send_reply(
    session: Session,
    comment_id: str,
    settings: Settings | None = None,
    client: httpx.AsyncClient | None = None,
) -> dict[str, Any]:
    comment = session.get(Comment, comment_id)
    if comment is None:
        raise RuntimeError("comment not found")
    if comment.reply_status != "approved":
        raise RuntimeError("sending requires approved status")
    text = comment.reply_draft or ""
    if not text:
        raise RuntimeError("no reply draft")
    if comment.owner_post_id and comment.post_id and comment.owner_post_id != comment.post_id:
        raise RuntimeError("comment does not belong to the selected post")
    cfg = settings or get_settings()
    if cfg.publish_dry_run or cfg.fake_social:
        comment.reply_status = "sent"
        comment.sent_external_id = f"dry-reply-{comment.id}"
        session.add(comment)
        session.flush()
        return {"status": "sent", "external_id": comment.sent_external_id, "dry_run": True}

    own = client is None
    http = client or httpx.AsyncClient(timeout=30.0)
    try:
        external_id = ""
        if comment.platform == "instagram":
            token = str((account_token(session, "instagram") or {}).get("token") or "")
            resp = await http.post(
                f"{GRAPH}/{comment.external_id}/replies",
                params={"message": text, "access_token": token},
            )
            resp.raise_for_status()
            external_id = str(resp.json().get("id") or "")
        elif comment.platform == "youtube":
            external_id = _youtube_reply(session, comment, text, cfg)
        elif comment.platform == "x":
            token = str((account_token(session, "x") or {}).get("token") or "")
            resp = await http.post(
                X_TWEETS,
                headers={"Authorization": f"Bearer {token}"},
                json={"text": text, "reply": {"in_reply_to_tweet_id": comment.external_id}},
            )
            resp.raise_for_status()
            external_id = str((resp.json().get("data") or {}).get("id") or "")
        elif comment.platform == "linkedin":
            sent = await _linkedin_reply(session, comment, text, http)
            if sent is None:
                comment.reply_status = "approved"
                session.add(comment)
                session.flush()
                return {"status": "manual", "copy": text}
            external_id = sent
        else:
            raise RuntimeError(f"unsupported platform {comment.platform}")
        comment.reply_status = "sent"
        comment.sent_external_id = external_id
        session.add(comment)
        session.flush()
        return {"status": "sent", "external_id": external_id}
    finally:
        if own:
            await http.aclose()


def _youtube_reply(session: Session, comment: Comment, text: str, settings: Settings) -> str:
    from googleapiclient.discovery import build

    from kural.publish.youtube import credentials_from_token

    token = account_token(session, "youtube")
    if not token:
        raise RuntimeError("YouTube is not connected")
    youtube = build(
        "youtube", "v3", credentials=credentials_from_token(token, settings), cache_discovery=False
    )
    response = (
        youtube.comments()
        .insert(
            part="snippet",
            body={"snippet": {"parentId": comment.external_id, "textOriginal": text}},
        )
        .execute()
    )
    return str(response.get("id") or "")


async def _linkedin_reply(
    session: Session, comment: Comment, text: str, client: httpx.AsyncClient
) -> str | None:
    token = account_token(session, "linkedin") or {}
    access = str(token.get("token") or "")
    scopes = token.get("scopes") or []
    if "w_member_social" not in scopes and scopes:
        return None
    post = session.get(PostRow, comment.post_id) if comment.post_id else None
    urn = (post.external_id if post is not None else None) or comment.parent_external_id
    if not access or not urn:
        return None
    encoded = str(urn).replace(":", "%3A")
    resp = await client.post(
        f"https://api.linkedin.com/rest/socialActions/{encoded}/comments",
        headers={
            "Authorization": f"Bearer {access}",
            "LinkedIn-Version": get_settings().linkedin_api_version,
            "X-Restli-Protocol-Version": "2.0.0",
            "Content-Type": "application/json",
        },
        json={"actor": token.get("person_urn"), "message": {"text": text}},
    )
    if resp.status_code in {401, 403}:
        return None
    resp.raise_for_status()
    return str(resp.headers.get("x-restli-id") or "")
