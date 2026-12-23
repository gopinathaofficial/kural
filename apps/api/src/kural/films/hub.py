"""Where the runner, the database and open browser pages meet.

The runner dials in to us, so nothing on the creator's computer has to accept connections.
One API process holds the link; the runner sends again whatever we missed.
"""

from __future__ import annotations

import asyncio
import hashlib
import logging
from collections import defaultdict
from contextlib import suppress
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import uuid4

from fastapi import HTTPException, WebSocket
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert

from kural.db.models import Film, FilmEvent, TraceSpan
from kural.db.session import session_scope
from kural.telemetry.redact import redact, redact_text

log = logging.getLogger("kural.films")
Message = dict[str, Any]
# Steps worth a place in the trace. Pictures and stage changes are only shown live.
TRACED = {"run": "tool", "edit": "tool", "read": "tool", "tool": "tool", "turn": "agent"}


def span_id(film_id: str, key: str) -> str:
    return hashlib.sha256(f"{film_id}:{key}".encode()).hexdigest()[:16]


def event_out(row: FilmEvent) -> Message:
    return {"seq": row.seq, "at": row.at.isoformat(), "who": row.who, "piece": row.piece,
            "kind": row.kind, "text": row.text, "detail": row.detail}


def film_out(row: Film) -> Message:
    return {"id": row.id, "topic": row.topic, "stage": row.stage, "status": row.status,
            "state": row.state, "trace_id": row.trace_id,
            "created_at": row.created_at.isoformat(), "updated_at": row.updated_at.isoformat()}


def save_film(film_id: str, state: Message) -> Message | None:
    with session_scope() as session:
        row = session.get(Film, film_id)
        if row is None:
            return None
        row.state = redact(state)
        row.stage, row.status = str(state["stage"]), str(state["status"])
        row.updated_at = datetime.now(UTC)
        session.flush()
        return film_out(row)


def _span(film: Film, event: Message) -> Message | None:
    detail, kind = event["detail"], TRACED.get(event["kind"])
    if kind is None or not film.trace_id or "ms" not in detail:
        return None
    turn, ended = str(detail.get("turn", "")), datetime.fromisoformat(event["at"])
    is_turn = event["kind"] == "turn"
    return {
        "span_id": span_id(film.id, turn if is_turn else f"e{event['seq']}"),
        "trace_id": film.trace_id,
        "parent_id": None if is_turn else span_id(film.id, turn),
        "service": "runner", "kind": kind, "name": event["text"][:200] or event["kind"],
        "actor": event["who"], "run_id": film.id,
        "status": "ok" if detail.get("ok", True) else "error",
        "error": None if detail.get("ok", True) else str(detail.get("output", ""))[:1000],
        "started_at": ended - timedelta(milliseconds=detail["ms"]), "ms": int(detail["ms"]),
        "attrs": {k: v for k, v in detail.items() if k not in ("ms", "ok", "turn")},
    }


def save_events(film_id: str, events: list[Message]) -> list[Message]:
    """Store what is new, without secrets, and say what was stored."""
    with session_scope() as session:
        film = session.get(Film, film_id)
        if film is None:
            return []
        last = session.scalar(
            select(func.max(FilmEvent.seq)).where(FilmEvent.film_id == film_id)
        ) or 0
        fresh = [
            {**e, "text": redact_text(str(e["text"])), "detail": redact(e.get("detail") or {})}
            for e in events if e["seq"] > last
        ]
        if not fresh:
            return []
        session.execute(insert(FilmEvent).on_conflict_do_nothing(), [
            {"film_id": film_id, "seq": e["seq"], "at": datetime.fromisoformat(e["at"]),
             "who": e["who"], "piece": e.get("piece"), "kind": e["kind"], "text": e["text"],
             "detail": e["detail"]} for e in fresh
        ])
        if spans := [s for e in fresh if (s := _span(film, e))]:
            session.execute(insert(TraceSpan).on_conflict_do_nothing(), spans)
        return fresh


def known() -> dict[str, int]:
    """The last event we hold for each film, so the runner can send only the rest."""
    with session_scope() as session:
        rows = session.execute(
            select(Film.id, func.coalesce(func.max(FilmEvent.seq), 0))
            .outerjoin(FilmEvent, FilmEvent.film_id == Film.id).group_by(Film.id)
        )
        return {film_id: int(seq) for film_id, seq in rows}


class Hub:
    def __init__(self) -> None:
        self.link: WebSocket | None = None
        self.info: Message = {}
        self.pending: dict[str, asyncio.Future[Message]] = {}
        self.pages: defaultdict[str, set[asyncio.Queue[Message]]] = defaultdict(set)
        self.terminals: dict[str, asyncio.Queue[Message | None]] = {}
        self._sending = asyncio.Lock()

    @property
    def online(self) -> bool:
        return self.link is not None

    async def send(self, message: Message) -> None:
        if self.link is None:
            raise HTTPException(503, "The runner isn't on, so Claude and Cursor can't work yet.")
        async with self._sending:
            await self.link.send_json(message)

    async def ask(self, order: str, /, **fields: Any) -> Message:
        """Give the runner an order and wait until it has accepted or refused it."""
        key = uuid4().hex
        self.pending[key] = asyncio.get_running_loop().create_future()
        try:
            await self.send({"type": order, "ask": key, **fields})
            reply = await asyncio.wait_for(self.pending[key], 20)
        except TimeoutError:
            raise HTTPException(504, "The runner didn't answer. Try again.") from None
        finally:
            self.pending.pop(key, None)
        if error := reply.get("error"):
            raise HTTPException(409, str(error))
        return reply

    def tell(self, film_id: str, message: Message) -> None:
        for queue in self.pages.get(film_id, ()):
            queue.put_nowait(message)

    async def receive(self, message: Message) -> None:
        kind = message["type"]
        if kind == "reply":
            waiting = self.pending.get(message["ask"])
            if waiting and not waiting.done():
                waiting.set_result(message)
        elif kind == "film":
            saved = await asyncio.to_thread(save_film, message["film"], message["state"])
            if saved:
                self.tell(message["film"], {"type": "film", "film": saved})
        elif kind == "events":
            for event in await asyncio.to_thread(save_events, message["film"], message["events"]):
                self.tell(message["film"], {"type": "event", "event": event})
        elif kind in ("term_out", "term_end"):
            if out := self.terminals.get(message["term"]):
                out.put_nowait(message)
        elif kind == "info":
            self.info = {k: v for k, v in message.items() if k != "type"}

    async def attach(self, socket: WebSocket) -> None:
        """Serve one runner until it leaves. A newer runner replaces an older one."""
        if self.link is not None:
            with suppress(Exception):
                await self.link.close(4000)
        self.link = socket
        await socket.send_json({"type": "known", "films": await asyncio.to_thread(known)})
        try:
            while True:
                message = await socket.receive_json()
                try:
                    await self.receive(message)
                except Exception:
                    log.exception("A runner message could not be handled")
        finally:
            if self.link is socket:
                self.link = None
                for waiting in self.pending.values():
                    if not waiting.done():
                        waiting.set_result({"error": "The runner stopped before answering."})
                for out in self.terminals.values():
                    out.put_nowait(None)


hub = Hub()
