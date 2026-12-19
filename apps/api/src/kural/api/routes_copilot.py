"""Copilot chat SSE and conversation history."""

from __future__ import annotations

import json
from collections.abc import AsyncIterator
from typing import Any

from fastapi import APIRouter
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from kural.copilot.agent import conversation_history, run_turn
from kural.db.session import session_scope

router = APIRouter(tags=["copilot"])


class ChatBody(BaseModel):
    conversation_id: str | None = None
    message: str


@router.post("/copilot/chat")
async def copilot_chat(body: ChatBody) -> StreamingResponse:
    async def events() -> AsyncIterator[str]:
        with session_scope() as session:
            async for item in run_turn(
                body.message, conversation_id=body.conversation_id, session=session
            ):
                event = str(item.get("event") or "message")
                yield f"event: {event}\ndata: {json.dumps(item, default=str)}\n\n"

    return StreamingResponse(events(), media_type="text/event-stream")


@router.get("/copilot/conversations/{conversation_id}")
def copilot_conversation(conversation_id: str) -> dict[str, Any]:
    with session_scope() as session:
        return {"id": conversation_id, "messages": conversation_history(session, conversation_id)}
