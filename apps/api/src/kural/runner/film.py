"""One film from topic to finished video. Claude directs, Cursor builds, the creator decides.

Everything is written to disk before it matters, so a film carries on after any stop.
"""

from __future__ import annotations

import asyncio
import json
import logging
import re
import time
from collections.abc import Callable
from contextlib import suppress
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal
from uuid import uuid4

from jinja2 import Environment, FileSystemLoader, StrictUndefined
from pydantic import BaseModel, Field, ValidationError

from kural.runner import agents
from kural.runner.agents import Json, Limit, TurnFailed

log = logging.getLogger("kural.runner")
ROUNDS = 3
PIECE_ID = r"^[a-z0-9][a-z0-9-]{0,39}$"
_prompts = Environment(
    loader=FileSystemLoader(Path(__file__).with_name("prompts")), undefined=StrictUndefined,
    trim_blocks=False,
)


class Shot(BaseModel):
    id: str = Field(pattern=r"^\d{2}$")
    line: str
    picture: str = Field(min_length=3)
    seconds: float = Field(gt=0, le=30)


class Source(BaseModel):
    claim: str
    url: str = Field(pattern=r"^https?://")
    title: str = ""


class Storyboard(BaseModel):
    title: str = Field(min_length=2)
    hook: str
    style: Literal["3d", "paper", "2d"]
    look: str
    why: str = ""
    shots: list[Shot] = Field(min_length=3, max_length=24)
    sources: list[Source] = []


class PiecePlan(BaseModel):
    id: str = Field(pattern=PIECE_ID)
    title: str
    file: str


class Pieces(BaseModel):
    pieces: list[PiecePlan] = Field(min_length=1, max_length=5)


class Verdict(BaseModel):
    ok: bool
    notes: str = ""


class Review(BaseModel):
    pieces: dict[str, Verdict]


def slug(text: str) -> str:
    words = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-").split("-")
    return "-".join(words[:6])[:48].strip("-") or "film"


def prompt(name: str, **values: Any) -> str:
    return _prompts.get_template(f"{name}.j2").render(**values)


async def probe(video: Path) -> Json:
    program = await asyncio.create_subprocess_exec(
        "ffprobe", "-v", "error", "-show_entries", "stream=codec_type,width,height:format=duration",
        "-of", "json", str(video), stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.DEVNULL,
    )
    out, _ = await program.communicate()
    data = json.loads(out or b"{}")
    streams = data.get("streams", [])
    picture: Json = next((s for s in streams if s["codec_type"] == "video"), {})
    return {"width": picture.get("width"), "height": picture.get("height"),
            "sound": any(s["codec_type"] == "audio" for s in streams),
            "seconds": round(float(data.get("format", {}).get("duration") or 0), 1)}


class Tools:
    """What a film needs from its surroundings. Tests hand in a pretend one."""

    claude_model = ""
    cursor_model = "grok-4.7-xhigh"

    def __init__(self) -> None:
        self.workers = asyncio.Semaphore(2)

    def box(self, command: list[str], *, who: str, film: Path, folder: Path) -> list[str]:
        raise NotImplementedError

    async def turn(self, who: str, session: str | None, resume: bool, text: str, *, film: Path,
                   folder: Path, emit: agents.Emit,
                   on_session: Callable[[str], None]) -> agents.Turn:
        if who == "claude":
            assert session
            command = agents.claude_command(session, resume, self.claude_model)
        else:
            command = agents.cursor_command(session, folder, self.cursor_model)
        return await agents.run_turn(
            self.box(command, who=who, film=film, folder=folder), text,
            who=who, folder=folder, emit=emit, on_session=on_session,
        )


class FilmJob:
    def __init__(self, home: Path, state: Json, tools: Tools,
                 changed: Callable[[FilmJob], None]) -> None:
        self.home, self.state, self.tools, self.changed = home, state, tools, changed
        self.folder = Path(state["path"])
        self.events_file = home / "events.jsonl"
        self.events: list[Json] = []
        if self.events_file.exists():
            for line in self.events_file.read_text().splitlines():
                with suppress(ValueError):
                    self.events.append(json.loads(line))
        self.task: asyncio.Task[None] | None = None
        self.recent: list[str] = []

    # --- memory ---

    @classmethod
    def create(cls, home: Path, reels: Path, order: Json, tools: Tools,
               changed: Callable[[FilmJob], None]) -> FilmJob:
        name = f"{slug(order['topic'])}-{order['film'][-5:].lower()}"
        folder = reels / name
        folder.mkdir(parents=True)
        home.mkdir(parents=True)
        state: Json = {
            "id": order["film"], "topic": order["topic"], "style": order["style"],
            "seconds": order["seconds"], "notes": order["notes"], "folder": name,
            "path": str(folder), "stage": "planning", "status": "working", "round": 1,
            "claude": str(uuid4()), "claude_started": False, "pieces": [], "asides": [],
            "turn": None, "talked": [], "message": "", "storyboard": None, "video": None,
        }
        job = cls(home, state, tools, changed)
        job.save()
        return job

    def save(self) -> None:
        temporary = self.home / "state.tmp"
        temporary.write_text(json.dumps(self.state, ensure_ascii=False, indent=1))
        temporary.replace(self.home / "state.json")
        self.changed(self)

    def set(self, **values: Any) -> None:
        self.state.update(values)
        self.save()

    def public(self) -> Json:
        hidden = ("path", "claude", "claude_started", "turn", "asides", "talked")
        return {k: v for k, v in self.state.items() if k not in hidden}

    def record(self, who: str, kind: str, text: str, detail: Json | None = None,
               piece: str | None = None) -> None:
        event = {"seq": (self.events[-1]["seq"] if self.events else 0) + 1,
                 "at": datetime.now(UTC).isoformat(), "who": who, "piece": piece, "kind": kind,
                 "text": text, "detail": detail or {}}
        self.events.append(event)
        with self.events_file.open("a") as out:
            out.write(json.dumps(event, ensure_ascii=False) + "\n")
        self.changed(self)

    # --- what the creator can do ---

    @property
    def busy(self) -> bool:
        return self.task is not None and not self.task.done()

    def start(self) -> None:
        if not self.busy:
            self.task = asyncio.create_task(self._run())

    async def halt(self) -> None:
        if self.task and not self.task.done():
            self.task.cancel()
            with suppress(asyncio.CancelledError):
                await self.task

    async def act(self, action: str, note: str) -> None:
        stage, status = self.state["stage"], self.state["status"]
        if action == "approve":
            if status != "you" or stage not in ("storyboard", "reviewing", "final"):
                raise ValueError("There's nothing to approve right now.")
            said = {"storyboard": "Approved the storyboard", "final": "Approved the film",
                    "reviewing": "Accepted the pieces as they are"}[stage]
            self.record("you", "decision", said, {"note": note})
            if note:
                self.state["asides"].append(note)
            if stage == "final":
                self.set(stage="done", status="done", message="")
                return
            self.set(stage="preparing" if stage == "storyboard" else "finishing",
                     status="working", message="")
            self.start()
        elif action == "change":
            if not note:
                raise ValueError("Say what should change.")
            self.record("you", "decision", note, {"stage": stage})
            self.state["asides"].append(note)
            if status == "you" or stage == "done":
                if stage == "reviewing":  # the creator's note is worth one more round
                    self.state["round"] = ROUNDS - 1
                    for piece in self.state["pieces"]:
                        if not piece["ok"]:
                            piece["notes"] = f"{piece['notes']}\n\nFrom the creator: {note}"
                back = {"storyboard": "planning", "reviewing": "building"}.get(stage, "finishing")
                self.set(stage=back, status="working", message="")
                self.start()
            else:
                self.save()
        elif action in ("pause", "stop"):
            if status in ("done", "stopped") or (action == "pause" and status == "you"):
                raise ValueError("Nothing is running.")
            await self.halt()
            self.set(status="paused" if action == "pause" else "stopped", message="")
            self.record("you", "decision", "Paused" if action == "pause" else "Stopped the job")
        elif action == "resume":
            if status in ("working", "you", "done"):
                raise ValueError("It isn't paused.")
            self.record("you", "decision", "Carried on")
            self.set(status="working", message="", until=None)
            self.start()
        else:
            raise ValueError("Unknown action")

    # --- the work ---

    async def _run(self) -> None:
        stages = {"planning": self._plan, "preparing": self._prepare, "building": self._build,
                  "reviewing": self._review, "finishing": self._finish}
        try:
            while self.state["status"] == "working":
                self.record("kural", "stage", self.state["stage"], {"round": self.state["round"]})
                await stages[self.state["stage"]]()
        except asyncio.CancelledError:
            raise
        except Limit as limit:
            until = limit.until
            when = f" It continues by itself at {agents.clock(until)}." if until else ""
            self.record("kural", "error", f"The allowance is used up.{when}", {"said": str(limit)})
            self.set(status="waiting", until=until,
                     message=f"The allowance is used up for now.{when} Nothing is lost.")
            if until:
                await asyncio.sleep(max(60, until - time.time() + 60))
                if self.state["status"] == "waiting":
                    self.set(status="working", message="", until=None)
                    await self._run()
        except Exception as exc:
            if not isinstance(exc, TurnFailed):
                log.exception("Film %s failed", self.state["id"])
            self.record("kural", "error", str(exc)[:1500] or type(exc).__name__)
            self.set(status="failed", message=str(exc)[:600] or type(exc).__name__)

    async def _claude(self, text: str) -> str:
        """One turn with the director, in the same conversation every time."""
        state = self.state
        if state["turn"]:
            text = prompt("carry_on", talked="claude" in state["talked"], job=text)
        asides = list(state["asides"])
        if asides:
            text += "\n\nFrom the creator, just now:\n" + "\n".join(f"- {a}" for a in asides)
        state["talked"] = [w for w in state["talked"] if w != "claude"]
        self.set(turn=state["stage"])

        def begun(_session: str) -> None:
            self.set(claude_started=True)

        said = await self._turn("claude", None, state["claude"], state["claude_started"], text,
                                self.folder, begun)
        state["asides"] = state["asides"][len(asides):]
        self.set(turn=None)
        return said

    async def _turn(self, who: str, piece: str | None, session: str | None, resume: bool,
                    text: str, folder: Path, on_session: Callable[[str], None]) -> str:
        key, since = uuid4().hex[:12], time.monotonic()
        seen: dict[str, float] = {}

        def emit(kind: str, line: str, detail: Json) -> None:
            self.record(who, kind, line, {**detail, "turn": key}, piece)

        def pictures(announce: bool = True) -> None:
            for path in (*folder.glob("look/*.jpg"), *folder.glob("*/look/*.jpg")):
                with suppress(OSError):
                    at = path.stat().st_mtime
                    if seen.get(str(path)) == at:
                        continue
                    seen[str(path)] = at
                    if announce and path.name in ("sheet.jpg", "film.jpg"):
                        self.record(who, "picture", "New stills", {
                            "file": f"{path.relative_to(self.folder)}", "v": int(at)}, piece)

        async def watch() -> None:
            while True:
                await asyncio.sleep(4)
                pictures()

        pictures(announce=False)
        watching = asyncio.create_task(watch())
        ok, said = False, ""
        usage: Json = {}
        try:
            turn = await self.tools.turn(who, session, resume, text, film=self.folder,
                                         folder=folder, emit=emit, on_session=on_session)
            ok, said, usage = True, turn.text, turn.usage
            return said
        except (Limit, TurnFailed) as exc:
            said = str(exc)
            raise
        finally:
            watching.cancel()
            pictures()
            self.record(who, "turn", f"{who.title()}: {self.state['stage']}", {
                "turn": key, "ok": ok, "prompt": text, "output": said[:6000], "usage": usage,
                "ms": int((time.monotonic() - since) * 1000)}, piece)

    async def _file[T: BaseModel](self, name: str, shape: type[T], text: str,
                                  extra: Callable[[T], str] = lambda _: "") -> T:
        """Ask Claude for a file and insist until it has the right shape."""
        if not self.state["turn"]:
            (self.folder / name).unlink(missing_ok=True)
        await self._claude(text)
        for attempt in range(3):
            try:
                found = shape.model_validate_json((self.folder / name).read_text())
                problem = extra(found)
                if not problem:
                    return found
            except FileNotFoundError:
                problem = f"{name} is missing."
            except ValidationError as exc:
                problem = "; ".join(f"{'.'.join(map(str, e['loc']))}: {e['msg']}"
                                    for e in exc.errors()[:8])
            if attempt < 2:
                self.record("kural", "check", f"{name} needs a fix: {problem}", {"ok": False})
                await self._claude(f"{name} can't be used yet: {problem}\nFix only that.")
        raise TurnFailed(f"{name} still isn't right after three tries: {problem}")

    async def _plan(self) -> None:
        state = self.state

        def drawn(board: Storyboard) -> str:
            missing = [s.id for s in board.shots
                       if not (self.folder / "sketches" / f"{s.id}.svg").is_file()]
            return f"these shots have no sketch: {', '.join(missing)}" if missing else ""

        if state["storyboard"]:
            old = self.folder / "storyboard-before.json"
            if not state["turn"]:
                old.unlink(missing_ok=True)  # never write through a link an agent left here
                old.write_text(json.dumps(state["storyboard"], ensure_ascii=False, indent=1))
            text = ("The creator wants the storyboard changed. The present one is in "
                    "storyboard-before.json. Write the whole new one to storyboard.json and update "
                    "the sketches to match, keeping everything they didn't mention.")
            board = await self._file("storyboard.json", Storyboard, text, drawn)
        else:
            text = prompt("plan", folder=self.folder, topic=state["topic"], style=state["style"],
                          seconds=state["seconds"], notes=state["notes"], recent=self.recent)
            board = await self._file("storyboard.json", Storyboard, text, drawn)
        self.set(storyboard=board.model_dump(), sketched=int(time.time()), stage="storyboard",
                 status="you", message="The storyboard is ready for you.")

    async def _prepare(self) -> None:
        def ready(plan: Pieces) -> str:
            for piece in plan.pieces:
                folder = self.folder / "pieces" / piece.id
                for need in ("BRIEF.md", "project.json"):
                    if not (folder / need).is_file():
                        return f"pieces/{piece.id}/{need} is missing"
            return ""

        style = self.state["storyboard"]["style"]
        plan = await self._file("pieces.json", Pieces, prompt("prepare", storyboard_style=style),
                                ready)
        self.set(stage="building", round=1, pieces=[
            {**p.model_dump(), "ok": False, "status": "waiting", "session": None, "notes": "",
             "said": "", "error": ""} for p in plan.pieces])

    async def _build(self) -> None:
        todo = [p for p in self.state["pieces"] if not p["ok"] and p["status"] != "built"]
        # All of them finish or fail before we go on; a limit stops the film, not its neighbours.
        results = await asyncio.gather(*(self._piece(p) for p in todo), return_exceptions=True)
        for result in results:
            if isinstance(result, BaseException):
                raise result
        self.set(stage="reviewing")

    async def _piece(self, piece: Json) -> None:
        folder = self.folder / "pieces" / piece["id"]
        async with self.tools.workers:
            text = prompt("build", notes=piece["notes"], title=piece["title"], file=piece["file"],
                          folder=folder)
            if piece["status"] == "building":
                text = prompt("carry_on", talked=piece["id"] in self.state["talked"], job=text)
            self.state["talked"] = [w for w in self.state["talked"] if w != piece["id"]]
            piece.update(status="building", error="")
            self.save()

            def begun(session: str) -> None:
                piece["session"] = session
                self.save()

            try:
                piece["said"] = await self._turn(
                    "cursor", piece["id"], piece["session"], True, text, folder, begun)
            except TurnFailed as exc:
                piece["error"] = str(exc)[:600]
            piece["status"] = "built"
            self.save()

    async def _review(self) -> None:
        state = self.state
        open_pieces = [p for p in state["pieces"] if not p["ok"]]

        def complete(review: Review) -> str:
            missing = [p["id"] for p in open_pieces if p["id"] not in review.pieces]
            return f"no verdict for {', '.join(missing)}" if missing else ""

        review = await self._file("review.json", Review, prompt(
            "review", round=state["round"], last=ROUNDS, pieces=open_pieces), complete)
        for piece in open_pieces:
            verdict = review.pieces[piece["id"]]
            piece.update(ok=verdict.ok, notes=verdict.notes,
                         status="good" if verdict.ok else "fixing")
            self.record("claude", "verdict", f"{piece['title']}: " + (
                "good" if verdict.ok else "sent back"), {"ok": verdict.ok, "notes": verdict.notes},
                piece["id"])
        if all(p["ok"] for p in state["pieces"]):
            self.set(stage="finishing")
        elif state["round"] >= ROUNDS:
            self.set(status="you", message="Some pieces still aren't right after three rounds. "
                     "Use them as they are, or say what matters most.")
        else:
            self.set(stage="building", round=state["round"] + 1)

    async def _finish(self) -> None:
        state, video = self.state, self.folder / "film/film.mp4"
        if not state["turn"]:
            state["before"] = video.stat().st_mtime if video.exists() else 0
        notes = "\n".join(state["asides"]) if state["video"] else ""
        if notes:
            state["asides"] = []
            state["wanted"] = notes
        said = await self._claude(prompt("finish", folder=self.folder,
                                         notes=state.get("wanted", "") if state["video"] else ""))
        for attempt in range(3):
            found = await probe(video) if video.exists() else {}
            if not found:
                problem = "film/film.mp4 doesn't exist"
            elif video.stat().st_mtime <= state["before"]:
                problem = "film/film.mp4 wasn't built again"
            elif (found["width"], found["height"]) != (1080, 1920):
                problem = f"it is {found['width']} by {found['height']}, not 1080 by 1920"
            elif not found["sound"]:
                problem = "it has no sound"
            elif found["seconds"] < 8:
                problem = f"it's only {found['seconds']} seconds long"
            else:
                at = int(video.stat().st_mtime)
                self.record("kural", "check", "The film is sound: size, length and audio pass",
                            {"ok": True, **found})
                self.set(video={"file": "film/film.mp4", "v": at, **found}, wanted="",
                         stage="final", status="you", said=said[:4000],
                         message="Your film is ready to watch.")
                return
            if attempt < 2:
                self.record("kural", "check", f"The film isn't finished: {problem}", {"ok": False})
                said = await self._claude(f"The film isn't finished: {problem}. Fix it and build "
                                          "again.")
        raise TurnFailed(f"The film isn't finished after three tries: {problem}")
