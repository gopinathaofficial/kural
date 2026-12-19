"""Draft comment replies with persona, post context, and KB snippets."""

from __future__ import annotations

from typing import Any, Literal

from langchain_core.messages import HumanMessage
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from kural.db.models import Comment, KbChunk, Persona, PostRow
from kural.llm.client import structured
from kural.llm.runtime import llm_pair

CommentKind = Literal["question", "praise", "critique", "spam", "idea"]


class ReplyDraft(BaseModel):
    text: str
    kind: CommentKind


def _persona(session: Session) -> dict[str, Any]:
    try:
        row = session.scalars(select(Persona)).first()
    except Exception:
        row = None
    if row is None or not hasattr(row, "tone"):
        return {"tone": "clear and helpful", "audience": "developers"}
    return {"tone": row.tone, "audience": row.audience, "dont": row.dont}


def _kb_snippets(session: Session, query: str) -> list[str]:
    tokens = [part for part in query.lower().split() if len(part) > 3][:6]
    if not tokens:
        return []
    hits: list[str] = []
    try:
        chunks = list(session.scalars(select(KbChunk).limit(50)))
    except Exception:
        return []
    for chunk in chunks:
        if not hasattr(chunk, "text"):
            continue
        text = chunk.text.lower()
        if any(token in text for token in tokens):
            hits.append(chunk.text[:400])
        if len(hits) >= 3:
            break
    return hits


def classify_heuristic(text: str) -> CommentKind:
    lowered = text.lower()
    if any(word in lowered for word in ("http://", "https://", "buy now", "crypto")):
        return "spam"
    if "?" in text or lowered.startswith(("how", "what", "why", "can ")):
        return "question"
    if any(word in lowered for word in ("idea", "you should", "please cover")):
        return "idea"
    if any(word in lowered for word in ("wrong", "actually", "but ")):
        return "critique"
    return "praise"


def draft_reply(session: Session, comment: Comment, llm: Any | None = None) -> ReplyDraft:
    post = session.get(PostRow, comment.post_id) if comment.post_id else None
    snippets = _kb_snippets(session, comment.text)
    persona = _persona(session)
    prompt = (
        "Draft a reply to this comment. At most 2 sentences, helpful, no links unless asked, "
        "thank-you only when genuine. Also classify as question, praise, critique, spam, or idea.\n"
        f"Persona: {persona}\n"
        f"Post: {post.caption if post is not None else {}}\n"
        f"Knowledge: {snippets}\n"
        f"Comment by {comment.author}: {comment.text}\n"
    )
    model = llm
    if model is None:
        chat, _reasoner = llm_pair()
        model = chat
    try:
        draft = structured(
            model,
            ReplyDraft,
            [HumanMessage(content=prompt)],
            node="inbox_draft",
        )
    except Exception:
        kind = classify_heuristic(comment.text)
        draft = ReplyDraft(text=_fallback_text(kind, comment), kind=kind)
    comment.reply_draft = draft.text
    comment.reply_status = "drafted"
    session.add(comment)
    session.flush()
    return draft


def _fallback_text(kind: CommentKind, comment: Comment) -> str:
    if kind == "question":
        return (
            "Good question. The short version is in the post; happy to go deeper on the tradeoff."
        )
    if kind == "praise":
        return "Glad this was useful."
    if kind == "critique":
        return "Fair point. The constraint I optimized for is in the caption."
    if kind == "idea":
        return "That would make a good follow-up. I will add it to the idea list."
    return "Thanks for reading."
