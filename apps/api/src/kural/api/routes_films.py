"""Films made by Claude and Cursor: start, watch, approve, take over."""

from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator
from contextlib import suppress
from pathlib import Path
from typing import Annotated, Any, Literal
from uuid import uuid4

from fastapi import APIRouter, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel, Field, StringConstraints
from sqlalchemy import select
from ulid import ULID

from kural.config import get_settings
from kural.db.models import Film, FilmEvent
from kural.db.session import session_scope
from kural.films.hub import event_out, film_out, hub
from kural.telemetry.audit import audit
from kural.telemetry.trace import trace_id

router = APIRouter(tags=["films"])
SHOWN = {".jpg", ".jpeg", ".png", ".webp", ".svg", ".mp4", ".srt"}
MAX_FILE = 1024**3
Text = Annotated[str, StringConstraints(strip_whitespace=True, max_length=4000)]


class FilmIn(BaseModel):
    topic: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=2000)]
    style: Literal["auto", "3d", "paper", "2d"] = "auto"
    seconds: int = Field(default=45, ge=15, le=90)
    notes: Text = ""


class ActIn(BaseModel):
    action: Literal["approve", "change", "pause", "resume", "stop"]
    note: Text = ""


class FilmOut(BaseModel):
    id: str
    topic: str
    stage: str
    status: str
    state: dict[str, Any]
    trace_id: str | None
    created_at: str
    updated_at: str


class RunnerOut(BaseModel):
    online: bool
    info: dict[str, Any]


def _get(film_id: str) -> dict[str, Any]:
    with session_scope() as session:
        row = session.get(Film, film_id)
        if row is None:
            raise HTTPException(404, "That film doesn't exist.")
        return film_out(row)


@router.get("/runner", response_model=RunnerOut)
async def runner() -> dict[str, Any]:
    return {"online": hub.online, "info": hub.info}


@router.get("/films", response_model=list[FilmOut])
def films() -> list[dict[str, Any]]:
    with session_scope() as session:
        rows = session.scalars(select(Film).order_by(Film.created_at.desc()).limit(100))
        return [film_out(row) for row in rows]


@router.post("/films", response_model=FilmOut, status_code=201)
async def start(body: FilmIn) -> dict[str, Any]:
    if not hub.online:
        raise HTTPException(503, "The runner isn't on, so Claude and Cursor can't work yet.")
    film_id = str(ULID())

    def save() -> None:
        with session_scope() as session:
            session.add(Film(id=film_id, topic=body.topic, stage="planning", status="working",
                             state=body.model_dump(), trace_id=trace_id() or uuid4().hex))

    await asyncio.to_thread(save)
    try:
        await hub.ask("start", film=film_id, **body.model_dump())
    except HTTPException:
        def undo() -> None:
            with session_scope() as session:
                if row := session.get(Film, film_id):
                    session.delete(row)

        await asyncio.to_thread(undo)
        raise
    return await asyncio.to_thread(_get, film_id)


@router.get("/films/{film_id}", response_model=FilmOut)
def film(film_id: str) -> dict[str, Any]:
    return _get(film_id)


@router.post("/films/{film_id}/act", response_model=FilmOut)
async def act(film_id: str, body: ActIn) -> dict[str, Any]:
    await asyncio.to_thread(_get, film_id)
    await hub.ask("act", film=film_id, action=body.action, note=body.note)
    return await asyncio.to_thread(_get, film_id)


@router.get("/films/{film_id}/events")
async def events(film_id: str, after: int = 0) -> StreamingResponse:
    await asyncio.to_thread(_get, film_id)

    def past() -> list[dict[str, Any]]:
        with session_scope() as session:
            rows = session.scalars(
                select(FilmEvent).where(FilmEvent.film_id == film_id, FilmEvent.seq > after)
                .order_by(FilmEvent.seq.desc()).limit(1500)
            )
            return [event_out(row) for row in rows][::-1]

    async def stream() -> AsyncIterator[str]:
        queue: asyncio.Queue[dict[str, Any]] = asyncio.Queue()
        hub.pages[film_id].add(queue)
        try:
            old = await asyncio.to_thread(past)
            seen = old[-1]["seq"] if old else after
            now = await asyncio.to_thread(_get, film_id)
            yield f"data: {json.dumps({'type': 'past', 'events': old, 'film': now})}\n\n"
            while True:
                try:
                    message = await asyncio.wait_for(queue.get(), 15)
                except TimeoutError:
                    yield ": still here\n\n"
                    continue
                if message["type"] == "event" and message["event"]["seq"] <= seen:
                    continue
                yield f"data: {json.dumps(message)}\n\n"
        finally:
            hub.pages[film_id].discard(queue)

    return StreamingResponse(stream(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


def _place(film_id: str, path: str) -> Path:
    _get(film_id)
    home = (Path(get_settings().data_dir) / "films" / film_id).resolve()
    target = (home / path).resolve()
    if not target.is_relative_to(home) or target.suffix.lower() not in SHOWN:
        raise HTTPException(404, "That file isn't there.")
    return target


@router.put("/runner/files/{film_id}/{path:path}", status_code=204)
async def hand_in(film_id: str, path: str, request: Request) -> None:
    """The runner gives us each picture and video, because Docker can't see its folders."""
    if request.scope["state"].get("actor") != "runner":
        raise HTTPException(403, "Only the runner hands in files.")
    target = await asyncio.to_thread(_place, film_id, path)
    part = target.with_name(f".{uuid4().hex}.part")
    size = 0
    try:
        await asyncio.to_thread(target.parent.mkdir, parents=True, exist_ok=True)
        with part.open("wb") as out:
            async for chunk in request.stream():
                size += len(chunk)
                if size > MAX_FILE:
                    raise HTTPException(413, "That file is too big.")
                await asyncio.to_thread(out.write, chunk)
        part.replace(target)
    finally:
        part.unlink(missing_ok=True)


@router.get("/films/{film_id}/files/{path:path}", response_class=FileResponse)
def file(film_id: str, path: str) -> FileResponse:
    target = _place(film_id, path)
    if not target.is_file():
        raise HTTPException(404, "That file isn't there.")
    # Agents drew these files, so a drawing must never be able to run as a page of ours.
    return FileResponse(target, headers={
        "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; img-src data:;"
                                   " sandbox",
        "X-Content-Type-Options": "nosniff", "Cache-Control": "private, max-age=60",
    })


@router.websocket("/runner/link")
async def link(socket: WebSocket) -> None:
    if socket.scope["state"].get("actor") != "runner":
        await socket.close(4403)
        return
    await socket.accept()
    with suppress(WebSocketDisconnect):
        await hub.attach(socket)


@router.websocket("/terminal")
async def terminal(socket: WebSocket, who: Literal["claude", "cursor"], film: str = "",
                   piece: str = "", cols: int = 100, rows: int = 30) -> None:
    """A real terminal in the page. Only the signed-in creator may open one."""
    if socket.scope["state"].get("actor") != "owner":
        await socket.close(4403)
        return
    await socket.accept()
    key = uuid4().hex
    out: asyncio.Queue[dict[str, Any] | None] = asyncio.Queue()
    hub.terminals[key] = out
    try:
        await hub.ask("term_open", term=key, who=who, film=film, piece=piece, cols=cols, rows=rows)
    except HTTPException as exc:
        hub.terminals.pop(key, None)
        await socket.send_json({"type": "term_end", "text": exc.detail})
        await socket.close()
        return
    await asyncio.to_thread(audit, "terminal opened", film or "free terminal",
                            detail={"who": who, "piece": piece}, by="owner")

    async def show() -> None:
        while (message := await out.get()) is not None:
            await socket.send_json(message)
            if message["type"] == "term_end":
                break
        await socket.close()

    showing = asyncio.create_task(show())
    try:
        while True:
            message = await socket.receive_json()
            if message.get("type") in ("term_in", "term_size"):
                await hub.send({**message, "term": key})
    except (WebSocketDisconnect, HTTPException, RuntimeError):
        pass
    finally:
        showing.cancel()
        hub.terminals.pop(key, None)
        with suppress(HTTPException):
            await hub.send({"type": "term_close", "term": key})
