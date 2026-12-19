"""Create an idea from a comment."""

from __future__ import annotations

from sqlalchemy.orm import Session
from ulid import ULID

from kural.db.models import Comment, Idea


def make_idea(session: Session, comment: Comment) -> Idea:
    idea = Idea(
        id=str(ULID()),
        title=(comment.text or "Comment idea")[:180],
        summary=comment.text,
        status="new",
        kind="comment",
        sources=[
            {"source_type": comment.platform, "url": "", "title": comment.author, "engagement": {}}
        ],
    )
    session.add(idea)
    session.flush()
    return idea
