"""Inbox sync, draft classification, approval gate, and make-idea."""

from __future__ import annotations

from typing import Any

import pytest

from kural.db.models import Comment, Idea
from kural.inbox.draft import draft_reply
from kural.inbox.ideas import make_idea
from kural.inbox.send import send_reply
from kural.inbox.sync import sync_inbox
from kural.llm.fake import FakeLLM


class FakeResult:
    def __init__(self, rows: list[Any]) -> None:
        self._rows = rows

    def first(self) -> Any:
        return self._rows[0] if self._rows else None

    def all(self) -> list[Any]:
        return list(self._rows)


class FakeSession:
    def __init__(self) -> None:
        self.comments: dict[str, Comment] = {}
        self.ideas: list[Idea] = []
        self.by_external: dict[str, Comment] = {}

    def add(self, row: Any) -> None:
        if isinstance(row, Comment):
            self.comments[row.id] = row
            self.by_external[row.external_id] = row
        if isinstance(row, Idea):
            self.ideas.append(row)

    def flush(self) -> None:
        return None

    def get(self, model: Any, key: str) -> Any:
        if model is Comment:
            return self.comments.get(key)
        return None

    def scalars(self, stmt: Any) -> FakeResult:
        return FakeResult(list(self.by_external.values()))


@pytest.mark.asyncio
async def test_inbox_sync_draft_send_and_idea() -> None:
    session = FakeSession()
    count = await sync_inbox(
        session,  # type: ignore[arg-type]
        fixtures=[
            {
                "platform": "instagram",
                "external_id": "c1",
                "author": "ada",
                "text": "How does CAP apply to Dynamo?",
                "like_count": 2,
            }
        ],
    )
    assert count == 1
    comment = session.by_external["c1"]
    llm = FakeLLM(
        {
            "inbox_draft": {
                "text": "CAP: pick two of consistency, availability, partition tolerance.",
                "kind": "question",
            }
        }
    )
    draft = draft_reply(session, comment, llm=llm)  # type: ignore[arg-type]
    assert draft.kind == "question"
    assert comment.reply_status == "drafted"
    with pytest.raises(RuntimeError, match="approved"):
        await send_reply(session, comment.id)  # type: ignore[arg-type]
    comment.reply_status = "approved"
    sent = await send_reply(session, comment.id)  # type: ignore[arg-type]
    assert sent["status"] == "sent"
    idea = make_idea(session, comment)  # type: ignore[arg-type]
    assert idea.kind == "comment"
    assert session.ideas
