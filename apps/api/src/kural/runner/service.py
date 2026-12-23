"""The runner: keeps the films going, and keeps Kural told."""

from __future__ import annotations

import asyncio
import json
import logging
from collections.abc import AsyncIterator
from contextlib import suppress
from pathlib import Path
from typing import Any

import httpx
import websockets

from kural.runner import box
from kural.runner.film import FilmJob, Tools
from kural.runner.terminal import Terminal, close_session

log = logging.getLogger("kural.runner")
Json = dict[str, Any]
BATCH = 200


class BoxedTools(Tools):
    def __init__(self, kit: Path) -> None:
        super().__init__()
        self.kit = kit
        self.sockets = {"claude": box.STATE / "run/claude", "cursor": box.STATE / "run/cursor"}

    async def start(self) -> None:
        await box.Proxy(self.sockets["claude"]).start()
        await box.Proxy(self.sockets["cursor"], box.CURSOR_HOSTS).start()

    def box(self, command: list[str], *, who: str, film: Path, folder: Path) -> list[str]:
        longest = str(60 * 60 * 1000)
        return box.boxed(
            command, who=who, film=film, folder=folder, sockets=self.sockets[who],
            tools=[self.kit],
            env={"LIB": str(self.kit), "BASH_DEFAULT_TIMEOUT_MS": str(20 * 60 * 1000),
                 "BASH_MAX_TIMEOUT_MS": longest},
        )


class Runner:
    def __init__(self, url: str, token: str, reels: Path, project: Path, state: Path,
                 tools: Tools) -> None:
        self.url, self.token, self.reels, self.project = url, token, reels, project
        self.state, self.tools = state, tools
        self.films: dict[str, FilmJob] = {}
        self.sent: dict[str, int] = {}
        self.told: dict[str, Json] = {}
        self.terminals: dict[str, Terminal] = {}
        self.out: asyncio.Queue[Json] = asyncio.Queue()
        self.dirty = asyncio.Event()
        self.given: set[tuple[str, str, int]] = set()

    def changed(self, _job: FilmJob) -> None:
        self.dirty.set()

    def load(self) -> None:
        for file in sorted((self.state / "films").glob("*/state.json")):
            try:
                job = FilmJob(file.parent, json.loads(file.read_text()), self.tools, self.changed)
            except (ValueError, KeyError):
                log.exception("Could not read %s", file)
                continue
            self.films[job.state["id"]] = job
        for job in self.films.values():
            # A film that was working when we stopped simply carries on.
            if job.state["status"] in ("working", "waiting"):
                job.state["status"] = "working"
                job.recent = self._recent(job)
                job.start()

    def _recent(self, but: FilmJob | None = None) -> list[str]:
        boards = [(j.state["storyboard"] or {}) for j in self.films.values() if j is not but]
        return [f"{b['title']} ({b['style']}): {b['look']}" for b in boards if b][-6:]

    # --- orders from Kural ---

    async def order(self, message: Json) -> Json:
        kind = message["type"]
        if kind == "start":
            job = FilmJob.create(self.state / "films" / message["film"], self.reels, message,
                                 self.tools, self.changed)
            job.recent = self._recent()
            self.films[message["film"]] = job
            self.sent[message["film"]] = 0
            job.start()
        elif kind == "act":
            job = self._film(message["film"])
            if message["action"] == "resume":
                await self._hand_back(job)
            await job.act(message["action"], message.get("note", ""))
        elif kind == "term_open":
            await self._open(message)
        return {}

    def _film(self, film_id: str) -> FilmJob:
        if film_id not in self.films:
            raise ValueError("The runner doesn't know this film.")
        return self.films[film_id]

    async def _hand_back(self, job: FilmJob) -> None:
        names = {"claude": self._name(job, "claude", "")}
        names |= {p["id"]: self._name(job, "cursor", p["id"]) for p in job.state["pieces"]}
        for name in names.values():
            await close_session(name)

    @staticmethod
    def _name(job: FilmJob, who: str, piece: str) -> str:
        return f"{job.state['id'][-8:].lower()}-{piece or who}"

    async def _open(self, message: Json) -> None:
        who, size = message["who"], (message["cols"], message["rows"])
        if message["film"]:
            job, piece = self._film(message["film"]), message["piece"]
            if job.busy:
                raise ValueError("Pause the film first, then you can take over.")
            if who == "claude":
                if not job.state["claude_started"]:
                    raise ValueError("Claude hasn't started on this film yet.")
                folder, session = job.folder, job.state["claude"]
                command = ["claude", "--strict-mcp-config", "--resume", session]
            else:
                found = next((p for p in job.state["pieces"] if p["id"] == piece), None)
                if not found or not found["session"]:
                    raise ValueError("Cursor hasn't started on that piece yet.")
                folder, session = job.folder / "pieces" / piece, found["session"]
                command = ["cursor-agent", "--sandbox", "disabled", "--workspace", str(folder),
                           "--resume", session]
            command = self.tools.box(command, who=who, film=job.folder, folder=folder)
            name = self._name(job, who, piece)
            if (key := piece or who) not in job.state["talked"]:
                job.state["talked"].append(key)
                job.record("you", "decision", f"Took over {who.title()}", {}, piece or None)
        else:
            command, folder = ["claude" if who == "claude" else "cursor-agent"], self.project
            name = f"free-{who}"
        term = message["term"]

        def ended() -> None:
            self.terminals.pop(term, None)
            self.say({"type": "term_end", "term": term, "text": "This terminal has closed."})

        self.terminals[term] = Terminal(
            name, command, folder, self.state / "tmux.conf", size,
            lambda text: self.say({"type": "term_out", "term": term, "text": text}), ended)

    # --- the link ---

    def say(self, message: Json) -> None:
        self.out.put_nowait(message)

    async def _hear(self, message: Json) -> None:
        kind = message["type"]
        if kind == "known":
            self.sent = {key: message["films"].get(key, -1) for key in self.films}
            self.told = {}
            self.dirty.set()
        elif kind == "term_in":
            if term := self.terminals.get(message["term"]):
                term.type(str(message["text"]))
        elif kind == "term_size":
            if term := self.terminals.get(message["term"]):
                term.resize(int(message["cols"]), int(message["rows"]))
        elif kind == "term_close":
            if term := self.terminals.pop(message["term"], None):
                term.close()
        else:
            try:
                reply = await self.order(message)
            except ValueError as exc:
                reply = {"error": str(exc)}
            except Exception as exc:
                log.exception("Order %s failed", kind)
                reply = {"error": f"The runner had a problem: {exc}"[:300]}
            self.say({"type": "reply", "ask": message["ask"], **reply})

    async def _hand_in(self, job: FilmJob, since: int) -> None:
        """Give Kural the pictures and videos before we mention them."""
        state, wanted = job.state, []
        if board := state["storyboard"]:
            wanted += [(f"sketches/{s['id']}.svg", state["sketched"]) for s in board["shots"]]
        if state["video"]:
            wanted.append((state["video"]["file"], state["video"]["v"]))
        wanted += [(e["detail"]["file"], e["detail"]["v"]) for e in job.events[since:]
                   if e["kind"] == "picture"]
        base = self.url.replace("ws", "http", 1).removesuffix("/link")
        async with httpx.AsyncClient(
            headers={"Authorization": f"Bearer {self.token}"}, timeout=120, trust_env=False
        ) as client:
            for name, version in wanted:
                key = (state["id"], name, version)
                path = (job.folder / name).resolve()
                # An agent could leave a link to somewhere else here. Only real files go.
                if key in self.given or not path.is_relative_to(job.folder) or not path.is_file():
                    continue

                async def read(source: Path = path) -> AsyncIterator[bytes]:
                    with source.open("rb") as file:
                        while chunk := await asyncio.to_thread(file.read, 1024 * 1024):
                            yield chunk

                try:
                    reply = await client.put(f"{base}/files/{state['id']}/{name}", content=read())
                    reply.raise_for_status()
                    self.given.add(key)
                except (httpx.HTTPError, OSError):
                    log.warning("Could not hand in %s", name)

    async def _report(self) -> None:
        """Send whatever Kural hasn't got. After a break this is the whole gap."""
        while True:
            await self.dirty.wait()
            self.dirty.clear()
            for film_id, job in list(self.films.items()):
                if (since := self.sent.get(film_id, -1)) < 0:
                    continue  # Kural has no such film, for example after it was cleared there
                await self._hand_in(job, since)
                if self.told.get(film_id) != (state := json.loads(json.dumps(job.public()))):
                    self.told[film_id] = state
                    self.say({"type": "film", "film": film_id, "state": state})
                new = [e for e in job.events[since:] if e["seq"] > since]
                for at in range(0, len(new), BATCH):
                    self.say({"type": "events", "film": film_id, "events": new[at:at + BATCH]})
                if new:
                    self.sent[film_id] = new[-1]["seq"]
            await asyncio.sleep(0.15)

    async def _connected(self, socket: websockets.ClientConnection) -> None:
        self.out = asyncio.Queue()
        self.say({"type": "info", "claude": True, "cursor": True,
                  "worker_model": self.tools.cursor_model})

        async def send() -> None:
            while True:
                await socket.send(json.dumps(await self.out.get()))

        async def hear() -> None:
            async for raw in socket:
                message = json.loads(raw)
                if message["type"] in ("start", "act", "term_open"):
                    order = asyncio.create_task(self._hear(message))
                    orders.add(order)
                    order.add_done_callback(orders.discard)
                else:
                    await self._hear(message)

        orders: set[asyncio.Task[None]] = set()
        tasks = [asyncio.create_task(t) for t in (send(), hear(), self._report())]
        try:
            await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
        finally:
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
            for term in self.terminals.values():
                term.close()
            self.terminals.clear()

    async def run(self) -> None:
        self.load()
        while True:
            with suppress(OSError, websockets.WebSocketException, TimeoutError):
                async with websockets.connect(
                    self.url, additional_headers={"Authorization": f"Bearer {self.token}"},
                    max_size=32 * 1024 * 1024, proxy=None,
                ) as socket:
                    log.info("Connected to Kural")
                    await self._connected(socket)
                    log.info("The link closed; films carry on and I'll reconnect")
            await asyncio.sleep(3)
