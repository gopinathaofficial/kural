"""The film loop with pretend agents, and the box with real ones' tools."""

from __future__ import annotations

import asyncio
import json
import shutil
import subprocess
from pathlib import Path
from typing import Any

import pytest

from kural.runner import agents, box, film
from kural.runner.film import FilmJob, Tools

ORDER = {"film": "01TESTFILM", "topic": "Why is the sky blue?", "style": "auto", "seconds": 40,
         "notes": ""}


class Pretend(Tools):
    """Does what each prompt asks for, badly when told to."""

    def __init__(self, bad_rounds: int = 0) -> None:
        super().__init__()
        self.bad_rounds, self.asked = bad_rounds, []  # type: ignore[var-annotated]
        self.stop_at: str | None = None
        self.limit_once = self.skip_board = False
        self.running = self.most = 0

    async def turn(self, who: str, session: Any, resume: bool, text: str, **kw: Any) -> agents.Turn:
        folder: Path = kw["folder"]
        kw["on_session"](session or f"cursor-{folder.name}")
        self.asked.append((who, resume, text))
        kw["emit"]("run", "ls", {"ok": True, "ms": 5, "output": "x"})
        if self.stop_at and self.stop_at in text:
            await asyncio.sleep(60)
        if who == "cursor":
            self.running += 1
            self.most = max(self.most, self.running)
            await asyncio.sleep(0.02)
            self.running -= 1
            return agents.Turn(text="built")
        if self.limit_once:
            self.limit_once = False
            raise agents.Limit("You've hit your limit")
        if "storyboard" in text and "Now prepare" not in text and "review round" not in text:
            if self.skip_board:
                self.skip_board = False
                return agents.Turn(text="oops")
            (folder / "sketches").mkdir(exist_ok=True)
            shots = [{"id": f"0{i}", "line": "a", "picture": "blue", "seconds": 4}
                     for i in (1, 2, 3)]
            for shot in shots:
                (folder / f"sketches/{shot['id']}.svg").write_text("<svg/>")
            (folder / "storyboard.json").write_text(json.dumps({
                "title": "Blue", "hook": "h", "style": "2d", "look": "l", "shots": shots}))
        elif "Now prepare" in text:
            for name in ("sun", "sky", "eye"):
                (folder / "pieces" / name).mkdir(parents=True, exist_ok=True)
                for need in ("BRIEF.md", "project.json"):
                    (folder / "pieces" / name / need).write_text("{}")
            (folder / "pieces.json").write_text(json.dumps({"pieces": [
                {"id": n, "title": n, "file": f"src/{n}.js"} for n in ("sun", "sky", "eye")]}))
        elif "review round" in text:
            good = self.bad_rounds <= 0
            self.bad_rounds -= 1
            (folder / "review.json").write_text(json.dumps({"pieces": {
                n: {"ok": good or n != "sky", "notes": "" if good else "1. Too dark"}
                for n in ("sun", "sky", "eye")}}))
        else:
            (folder / "film").mkdir(exist_ok=True)
            (folder / "film/film.mp4").write_bytes(b"x")
        return agents.Turn(text="done", usage={"output": 3})


@pytest.fixture
def job(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Any:
    async def probe(_video: Path) -> dict[str, Any]:
        return {"width": 1080, "height": 1920, "sound": True, "seconds": 40.0}

    monkeypatch.setattr(film, "probe", probe)

    def make(tools: Tools) -> FilmJob:
        return FilmJob.create(tmp_path / "state", tmp_path / "reels", ORDER, tools, lambda _: None)

    (tmp_path / "reels").mkdir()
    return make


async def settle(job: FilmJob) -> None:
    assert job.task
    await asyncio.wait_for(asyncio.shield(job.task), 10)


async def test_topic_to_film_with_two_approvals(job: Any) -> None:
    tools = Pretend(bad_rounds=1)
    one = job(tools)
    one.start()
    await settle(one)
    assert (one.state["stage"], one.state["status"]) == ("storyboard", "you")
    await one.act("approve", "make it warm")
    await settle(one)
    assert (one.state["stage"], one.state["status"], one.state["round"]) == ("final", "you", 2)
    assert "make it warm" in next(t for w, _, t in tools.asked if "Now prepare" in t)
    built = [t for w, _, t in tools.asked if w == "cursor"]
    assert len(built) == 4 and "Too dark" in built[-1]  # only the weak piece goes back
    assert tools.most == 2
    await one.act("change", "slower ending")
    await settle(one)
    assert "slower ending" in tools.asked[-1][2]
    await one.act("approve", "")
    assert one.state["status"] == "done"
    assert [e["seq"] for e in one.events] == list(range(1, len(one.events) + 1))
    assert "claude" not in one.public() and "path" not in one.public()


async def test_three_weak_rounds_ask_the_creator(job: Any) -> None:
    one = job(Pretend(bad_rounds=9))
    one.start()
    await settle(one)
    await one.act("approve", "")
    await settle(one)
    assert (one.state["stage"], one.state["status"], one.state["round"]) == ("reviewing", "you", 3)
    await one.act("change", "forget the clouds")
    await settle(one)
    assert one.state["round"] == 3
    await one.act("approve", "")
    await settle(one)
    assert one.state["stage"] == "final"


async def test_pause_and_restart_lose_nothing(job: Any) -> None:
    tools = Pretend()
    tools.stop_at = "Now prepare"
    one = job(tools)
    one.start()
    await settle(one)
    await one.act("approve", "")
    await asyncio.sleep(0.05)
    await one.act("pause", "")
    assert one.state["status"] == "paused"
    with pytest.raises(ValueError):
        await one.act("approve", "")
    tools.stop_at = None
    # A new runner reads the same film from disk.
    again = FilmJob(one.home, json.loads((one.home / "state.json").read_text()), tools,
                    lambda _: None)
    assert len(again.events) == len(one.events)
    await again.act("resume", "")
    await settle(again)
    assert again.state["stage"] == "final"
    assert any("stopped part-way" in t and "Now prepare" in t for _, _, t in tools.asked)


async def test_limit_waits_and_missing_file_is_asked_for_again(job: Any) -> None:
    tools = Pretend()
    tools.limit_once = tools.skip_board = True
    one = job(tools)
    one.start()
    await settle(one)
    assert one.state["status"] == "waiting"
    await one.act("resume", "")
    await settle(one)
    assert one.state["stage"] == "storyboard"
    assert "storyboard.json is missing" in tools.asked[-1][2]


def test_both_tools_read_into_the_same_events() -> None:
    folder, seen = Path("/f"), []

    def emit(kind: str, text: str, detail: dict[str, Any]) -> None:
        seen.append((kind, text, detail.get("ok")))

    turn = agents.Turn()
    for line in (
        {"type": "assistant", "message": {"content": [
            {"type": "tool_use", "id": "1", "name": "Write",
             "input": {"file_path": "/f/a.js", "content": "x"}}]}},
        {"type": "user", "message": {"content": [
            {"type": "tool_result", "tool_use_id": "1", "content": "ok"}]}},
        {"type": "rate_limit_event", "rate_limit_info": {"status": "rejected", "resetsAt": 9}},
    ):
        agents.read_claude(line, turn, emit, folder)
    for sub, result in (("started", None), ("completed", {"success": {"exitCode": 1,
                                                                    "stdout": "no"}})):
        agents.read_cursor({"type": "tool_call", "subtype": sub, "call_id": "2", "tool_call": {
            "shellToolCall": {"args": {"command": "false"}, "result": result}}}, turn, emit, folder)
    assert seen == [("start", "a.js", None), ("edit", "a.js", True), ("start", "false", None),
                    ("run", "false", False)]
    assert turn.until == 9


async def test_proxy_refuses_this_computer() -> None:
    assert await box.allowed_address("localhost", 443, ()) is None
    assert await box.allowed_address("192.168.1.1", 443, ()) is None
    assert await box.allowed_address("169.254.169.254", 80, ()) is None
    assert await box.allowed_address("1.1.1.1", 22, ()) is None
    assert await box.allowed_address("1.1.1.1", 443, ("cursor.sh",)) is None
    assert await box.allowed_address("1.1.1.1", 443, ()) == "1.1.1.1"


@pytest.mark.skipif(not shutil.which("bwrap") or not (Path.home() / ".cursor").exists(),
                    reason="needs the creator's computer")
@pytest.mark.parametrize("who", ["claude", "cursor"])
def test_box_hides_the_computer(who: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(box, "STATE", tmp_path / "state")
    film_folder = Path.home() / f"kural/reels/box-test-{who}"
    folder = film_folder / "pieces/one"
    folder.mkdir(parents=True)
    (tmp_path / "run").mkdir()
    script = (
        "touch ok.txt; echo x > ../two.txt; echo x > ~/box-leak;"
        "ls ~/kural | grep -v reels && echo LEAK project; ls /mnt | grep . && echo LEAK windows;"
        "for f in skills/x settings.json CLAUDE.md hooks/x; do echo x 2>/dev/null >> ~/.claude/$f;"
        " done 2>/dev/null; env | grep -i token && echo LEAK env;"
        "ls ~/.claude/projects 2>/dev/null | grep -v box-test && echo LEAK history;"
        "(exec 3<>/dev/tcp/127.0.0.1/8000) 2>/dev/null && echo LEAK network;"
        "ls /run/docker.sock /var/run/docker.sock 2>/dev/null && echo LEAK docker; echo end"
    )
    if who == "cursor":
        script += "; ls ~/.claude/.credentials.json 2>/dev/null && echo LEAK login"
    claude = Path.home() / ".claude"
    before = (claude / "settings.json").read_text()
    try:
        done = subprocess.run(
            box.boxed(["bash", "-c", script], who=who, film=film_folder, folder=folder,
                      sockets=tmp_path / "run", tools=[]),
            capture_output=True, text=True, timeout=20, check=False)
        assert done.stdout.strip() == "end", done.stdout + done.stderr
        assert (folder / "ok.txt").exists()
        # What matters is the real disk: writes elsewhere only reach memory that is thrown away.
        assert (claude / "settings.json").read_text() == before
        for left in (claude / "skills/x", claude / "hooks/x", film_folder / "pieces/two.txt",
                     Path.home() / "box-leak"):
            assert not left.exists(), left
    finally:
        shutil.rmtree(film_folder)
        slug = str(film_folder).replace("/", "-")
        shutil.rmtree(Path.home() / ".claude/projects" / slug, ignore_errors=True)
