"""Render parametric Manim clips (apps/manim) for reel backdrops. Optional: degrades to a gradient when absent.

Manim needs cairo/pango, so it lives in its own environment (see apps/manim/runner.py). Point
``KURAL_MANIM_PYTHON`` at that environment's Python; ``KURAL_MANIM_RUNNER`` defaults to the repo copy.
"""

from __future__ import annotations

import asyncio
import json
import os
import subprocess
from pathlib import Path
from typing import Any

TEMPLATES = ("descent", "network_flow")


def _python() -> Path:
    return Path(os.environ.get("KURAL_MANIM_PYTHON") or Path.home() / ".cache/kural/manim-env/bin/python")


def _runner() -> Path | None:
    env = os.environ.get("KURAL_MANIM_RUNNER")
    candidates = [Path(env)] if env else []
    here = Path(__file__).resolve()
    candidates += [p / "apps" / "manim" / "runner.py" for p in here.parents]
    return next((c for c in candidates if c.is_file()), None)


def available() -> bool:
    return _python().is_file() and _runner() is not None


def _render_sync(name: str, params: dict[str, Any], out: Path, hold_seconds: float) -> bool:
    runner = _runner()
    if runner is None or not _python().is_file():
        return False
    env = {**os.environ, "KURAL_MANIM_BIN": str(_python().with_name("manim"))}
    env["PATH"] = f"{_python().parent}:{env.get('PATH', '')}"
    raw = subprocess.run(
        [str(_python()), str(runner), "template", name, json.dumps(params)],
        capture_output=True, text=True, timeout=300, env=env, check=False,
    ).stdout.strip().splitlines()
    try:
        result = json.loads(raw[-1])
    except (IndexError, ValueError):
        return False
    if not result.get("ok"):
        return False
    # Hold the last frame so the clip covers the whole scene (the player does not loop it).
    pad = max(0.0, hold_seconds - float(result.get("duration") or 0.0))
    proc = subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-i", result["path"], "-vf", f"tpad=stop_mode=clone:stop_duration={pad:.2f}",
         "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18", "-an", str(out)],
        capture_output=True, timeout=300, check=False,
    )
    return proc.returncode == 0 and out.is_file()


async def render_clip(name: str, params: dict[str, Any], out: Path, scene_seconds: float) -> bool:
    if name not in TEMPLATES:
        return False
    return await asyncio.to_thread(_render_sync, name, params, out, scene_seconds + 0.5)
