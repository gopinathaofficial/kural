"""Run one turn of Claude Code or Cursor and turn its output into plain events."""

from __future__ import annotations

import asyncio
import json
import os
import signal
import time
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

Json = dict[str, Any]
Emit = Callable[..., None]
CLAUDE_TOOLS = "Bash,Read,Edit,Write,Glob,Grep,Skill,WebSearch,WebFetch"
IDLE_S = 45 * 60  # a full render is the longest quiet stretch
KEPT = 6000


class Limit(Exception):
    """The plan's allowance is used up. ``until`` is when it comes back, if known."""

    def __init__(self, text: str, until: float | None = None) -> None:
        super().__init__(text)
        self.until = until


class TurnFailed(Exception):
    pass


@dataclass
class Turn:
    session: str | None = None
    text: str = ""
    error: str = ""
    until: float | None = None
    usage: Json = field(default_factory=dict)
    waiting: dict[str, tuple[float, str, str, Json]] = field(default_factory=dict)


def _short(path: Any, folder: Path) -> str:
    text = str(path or "")
    return text.removeprefix(f"{folder}/")


def _cut(value: Any) -> str:
    if isinstance(value, list):
        value = "\n".join(
            str(p.get("text", f"[{p.get('type', 'item')}]")) if isinstance(p, dict) else str(p)
            for p in value
        )
    text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
    return text if len(text) <= KEPT else f"{text[:KEPT // 2]}\n…\n{text[-KEPT // 2:]}"


def describe(name: str, given: Json, folder: Path) -> tuple[str, str, Json]:
    """Kind, one readable line, and the details worth keeping, for either tool's actions."""
    key = name.lower().removesuffix("toolcall")
    path = _short(given.get("file_path") or given.get("path") or given.get("notebook_path"), folder)
    if key in ("bash", "shell"):
        command = str(given.get("command", ""))
        return "run", command[:300], {"command": command[:KEPT],
                                      "why": str(given.get("description", ""))[:300]}
    if key in ("write", "edit", "multiedit", "strreplace", "delete", "applypatch"):
        change = given.get("new_string") or given.get("content") or given.get("streamContent") or ""
        return "edit", path or "files", {"path": path, "change": str(change)[:KEPT],
                                         "before": str(given.get("old_string") or "")[:KEPT]}
    if key == "read":
        return "read", path, {"path": path}
    if key in ("glob", "grep", "ls", "semsearch"):
        what = given.get("pattern") or given.get("query") or given.get("globPattern") or path
        return "read", f"Search {what}", {}
    if key == "skill":
        return "tool", f"Use the {given.get('skill', '')} skill", {}
    if key == "websearch":
        what = given.get("query") or given.get("searchTerm") or ""
        return "tool", f"Search the web: {what}", {}
    if key == "webfetch":
        return "tool", f"Open {given.get('url', '')}", {}
    return "tool", name.removesuffix("ToolCall"), {"input": _cut(given)}


def _begin(turn: Turn, emit: Emit, key: str, name: str, given: Json, folder: Path) -> None:
    kind, text, detail = describe(name, given, folder)
    turn.waiting[key] = (time.monotonic(), kind, text, detail)
    emit("start", text, {"call": key, "as": kind})


def _finish(turn: Turn, emit: Emit, key: str, ok: bool, output: Any) -> None:
    if (began := turn.waiting.pop(key, None)) is None:
        return
    since, kind, text, detail = began
    emit(kind, text, {**detail, "call": key, "ok": ok, "output": _cut(output),
                      "ms": int((time.monotonic() - since) * 1000)})


def read_claude(line: Json, turn: Turn, emit: Emit, folder: Path) -> None:
    kind = line.get("type")
    if kind == "system" and line.get("subtype") == "init":
        turn.session = line.get("session_id")
    elif kind == "assistant":
        for part in line["message"].get("content", []):
            if part["type"] == "text" and part["text"].strip():
                emit("say", part["text"].strip(), {})
            elif part["type"] == "tool_use":
                _begin(turn, emit, part["id"], part["name"], part.get("input") or {}, folder)
    elif kind == "user":
        content = line["message"].get("content", [])
        for part in content if isinstance(content, list) else []:
            if part.get("type") == "tool_result":
                _finish(turn, emit, part["tool_use_id"], not part.get("is_error"),
                        part.get("content") or "")
    elif kind == "rate_limit_event":
        info = line.get("rate_limit_info") or {}
        if info.get("status") == "rejected":
            turn.until = float(info.get("resetsAt") or 0) or None
        windows = info.get("unifiedWindows") or {}
        turn.usage["allowance"] = {k: v.get("utilization") for k, v in windows.items()}
    elif kind == "result":
        turn.text = str(line.get("result") or "")
        used = line.get("usage") or {}
        turn.usage |= {
            "input": sum(int(used.get(k) or 0) for k in (
                "input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens")),
            "output": int(used.get("output_tokens") or 0),
        }
        if line.get("is_error"):
            turn.error = turn.text or str(line.get("subtype") or "Claude stopped with an error")


def read_cursor(line: Json, turn: Turn, emit: Emit, folder: Path) -> None:
    kind, sub = line.get("type"), line.get("subtype")
    if kind == "system" and sub == "init":
        turn.session = line.get("session_id")
    elif kind == "assistant":
        text = "".join(p.get("text", "") for p in line["message"].get("content", [])).strip()
        if text:
            emit("say", text, {})
    elif kind == "tool_call":
        name, call = next(((k, v) for k, v in line["tool_call"].items() if isinstance(v, dict)),
                          ("tool", {}))
        if name == "getMcpToolsToolCall":
            return
        if sub == "started":
            _begin(turn, emit, line["call_id"], name, call.get("args") or {}, folder)
        elif sub == "completed":
            result = call.get("result") or {}
            good = result.get("success")
            body = good if good is not None else result
            code = body.get("exitCode") if isinstance(body, dict) else None
            if isinstance(body, dict):
                body = body.get("stdout") or body.get("content") or body.get("diffString") or body
            _finish(turn, emit, line["call_id"], good is not None and not code, body)
    elif kind == "result":
        turn.text = str(line.get("result") or "")
        if line.get("is_error"):
            turn.error = turn.text or "Cursor stopped with an error"


def claude_command(session: str, resume: bool, model: str) -> list[str]:
    return ["claude", "-p", "--output-format", "stream-json", "--verbose", "--strict-mcp-config",
            "--tools", CLAUDE_TOOLS, "--allowedTools", CLAUDE_TOOLS,
            *(["--model", model] if model else []),
            "--resume" if resume else "--session-id", session]


def cursor_command(session: str | None, folder: Path, model: str) -> list[str]:
    return ["cursor-agent", "-p", "--trust", "--force", "--sandbox", "disabled",
            "--workspace", str(folder), "--model", model, "--output-format", "stream-json",
            *(["--resume", session] if session else [])]


def _limited(text: str) -> bool:
    low = text.lower()
    return any(w in low for w in ("usage limit", "session limit", "hit your limit", "rate limit",
                                  "limit reached", "weekly limit", "out of usage"))


async def run_turn(command: list[str], prompt: str, *, who: str, folder: Path, emit: Emit,
                   on_session: Callable[[str], None] | None = None) -> Turn:
    """Run to the end. Cancelling stops the program and everything it started."""
    read = read_claude if who == "claude" else read_cursor
    turn, errors = Turn(), deque[str](maxlen=30)
    program = await asyncio.create_subprocess_exec(
        *command, stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE, start_new_session=True, limit=64 * 1024 * 1024,
    )
    assert program.stdin and program.stdout and program.stderr
    stderr = program.stderr

    async def complain() -> None:
        async for raw in stderr:
            errors.append(raw.decode("utf-8", "replace").rstrip())

    complaining = asyncio.create_task(complain())
    try:
        program.stdin.write(prompt.encode())
        await program.stdin.drain()
        program.stdin.close()
        while True:
            try:
                raw = await asyncio.wait_for(program.stdout.readline(), IDLE_S)
            except TimeoutError:
                raise TurnFailed(f"{who.title()} went quiet for {IDLE_S // 60} minutes") from None
            if not raw:
                break
            try:
                line = json.loads(raw)
            except ValueError:
                errors.append(raw.decode("utf-8", "replace").strip()[:500])
                continue
            had = turn.session
            read(line, turn, emit, folder)
            if turn.session and turn.session != had and on_session:
                on_session(turn.session)
        code = await program.wait()
    finally:
        if program.returncode is None:
            os.killpg(program.pid, signal.SIGTERM)
            try:
                await asyncio.wait_for(program.wait(), 5)
            except TimeoutError:
                os.killpg(program.pid, signal.SIGKILL)
        complaining.cancel()
    if code != 0 and not turn.error:
        turn.error = "\n".join(errors)[-1500:] or f"{who.title()} stopped with code {code}"
    if turn.error:
        if turn.until or _limited(turn.error):
            raise Limit(turn.error, turn.until)
        raise TurnFailed(turn.error)
    return turn


def clock(at: float) -> str:
    return datetime.fromtimestamp(at).strftime("%H:%M")
