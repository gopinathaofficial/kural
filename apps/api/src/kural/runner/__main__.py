"""Start the runner: ``uv run --project apps/api python -m kural.runner``."""

from __future__ import annotations

import asyncio
import logging
import os
from pathlib import Path

from kural.runner import box
from kural.runner.service import BoxedTools, Runner

PROJECT = Path(__file__).resolve().parents[5]


def setting(name: str) -> str:
    """Read one value from Kural's .env without loading the others into this program."""
    if value := os.environ.get(name):
        return value
    for line in (PROJECT / ".env").read_text().splitlines():
        key, _, value = line.partition("=")
        if key.strip() == name:
            return value.strip().strip("\"'")
    return ""


async def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    token = setting("KURAL_RUNNER_TOKEN")
    if len(token) < 24:
        raise SystemExit("Set KURAL_RUNNER_TOKEN in .env first (scripts/runner.sh does it).")
    box.STATE.mkdir(parents=True, exist_ok=True, mode=0o700)
    tools = BoxedTools(Path.home() / "lemo-opuscar")
    tools.claude_model = setting("KURAL_CLAUDE_MODEL")
    tools.cursor_model = setting("KURAL_CURSOR_MODEL") or tools.cursor_model
    await tools.start()
    url = setting("KURAL_LINK_URL") or "ws://127.0.0.1:8000/api/runner/link"
    await Runner(url, token, PROJECT / "reels", PROJECT, box.STATE, tools).run()


asyncio.run(main())
