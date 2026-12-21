#!/usr/bin/env python3
"""Render Manim clips safely: used by the MCP server, the CLI and the Kural API.

CLI: runner.py template <name> '<json params>' [--out FILE]     runner.py code FILE.py [--scene Name]
Run with the Python of an environment that has `manim` installed (see apps/manim/README in repo docs).
"""

from __future__ import annotations

import ast
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
OUT_DIR = Path(os.environ.get("KURAL_MANIM_OUT", HERE / "out")).resolve()
TEMPLATES = {"descent": ("descent.py", "Descent"), "network_flow": ("network_flow.py", "NetworkFlow")}
TIMEOUT_S = int(os.environ.get("KURAL_MANIM_TIMEOUT", "240"))

ALLOWED_IMPORTS = {"manim", "numpy", "math", "random", "colorsys", "itertools", "functools", "typing", "json"}
BANNED_NAMES = {"open", "exec", "eval", "compile", "__import__", "input", "breakpoint", "globals", "locals", "getattr", "setattr", "delattr", "vars"}
PRELUDE = (
    "from manim import *\n"
    "config.pixel_width, config.pixel_height = 1080, 1920\n"
    "config.frame_width, config.frame_height = 9.0, 16.0\n"
    'config.background_color = "#06080f"\n'
)


class Rejected(ValueError):
    pass


def validate_code(code: str) -> None:
    """Reject anything that could touch files, processes or the network. Manim scenes need none of it."""
    if len(code) > 40_000:
        raise Rejected("code too long")
    try:
        tree = ast.parse(code)
    except SyntaxError as exc:
        raise Rejected(f"syntax error: {exc}") from exc
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name.split(".")[0] not in ALLOWED_IMPORTS:
                    raise Rejected(f"import not allowed: {alias.name}")
        elif isinstance(node, ast.ImportFrom):
            if (node.module or "").split(".")[0] not in ALLOWED_IMPORTS:
                raise Rejected(f"import not allowed: {node.module}")
        elif isinstance(node, ast.Name) and node.id in BANNED_NAMES:
            raise Rejected(f"name not allowed: {node.id}")
        elif isinstance(node, ast.Attribute) and node.attr.startswith("__"):
            raise Rejected(f"dunder attribute not allowed: {node.attr}")


def _scene_name(code: str) -> str:
    m = re.search(r"^class\s+(\w+)\s*\(\s*(?:\w*Scene)\s*\)", code, re.M)
    if not m:
        raise Rejected("no Scene subclass found")
    return m.group(1)


def _manim_cmd() -> list[str]:
    exe = os.environ.get("KURAL_MANIM_BIN") or shutil.which("manim") or str(Path(sys.executable).with_name("manim"))
    return [exe]


def _render(script: Path, scene: str, params: dict[str, Any], out_file: Path) -> dict[str, Any]:
    out_file.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="kural-manim-") as work:
        env = {
            "PATH": os.environ.get("PATH", ""),
            "HOME": work,
            "KURAL_MANIM_PARAMS": json.dumps(params),
            "LANG": "C.UTF-8",
        }
        cmd = [*_manim_cmd(), "render", "-ql", "--fps", "30", "--format", "mp4", "--media_dir", work, "-o", "clip", str(script), scene]
        t0 = time.time()
        try:
            proc = subprocess.run(cmd, cwd=work, env=env, capture_output=True, text=True, timeout=TIMEOUT_S)
        except subprocess.TimeoutExpired:
            return {"ok": False, "error": f"render timed out after {TIMEOUT_S}s"}
        produced = sorted(Path(work).rglob("clip.mp4"))
        if proc.returncode != 0 or not produced:
            return {"ok": False, "error": (proc.stderr or proc.stdout)[-1500:]}
        # manim -ql renders at 480p; the prelude set 1080x1920, so the file is already portrait full size
        shutil.copy2(produced[0], out_file)
        return {"ok": True, "path": str(out_file), "seconds": round(time.time() - t0, 1)}


def probe_seconds(path: Path) -> float | None:
    try:
        out = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
            capture_output=True, text=True, timeout=20,
        ).stdout.strip()
        return round(float(out), 2)
    except Exception:
        return None


def render_template(name: str, params: dict[str, Any] | None = None, out_file: Path | None = None) -> dict[str, Any]:
    if name not in TEMPLATES:
        return {"ok": False, "error": f"unknown template {name}; have {sorted(TEMPLATES)}"}
    params = params or {}
    key = hashlib.sha256(json.dumps([name, params], sort_keys=True).encode()).hexdigest()[:16]
    out_file = out_file or OUT_DIR / f"{name}-{key}.mp4"
    if out_file.is_file():
        return {"ok": True, "path": str(out_file), "cached": True, "duration": probe_seconds(out_file)}
    filename, scene = TEMPLATES[name]
    result = _render(HERE / "templates" / filename, scene, params, out_file)
    if result.get("ok"):
        result["duration"] = probe_seconds(out_file)
    return result


def render_code(code: str, scene: str | None = None) -> dict[str, Any]:
    try:
        validate_code(code)
        scene = scene or _scene_name(code)
    except Rejected as exc:
        return {"ok": False, "error": f"rejected: {exc}"}
    full = code if "from manim import" in code else PRELUDE + code
    if "config.pixel_width" not in full:
        full = PRELUDE + full
    key = hashlib.sha256(full.encode()).hexdigest()[:16]
    out_file = OUT_DIR / f"code-{key}.mp4"
    if out_file.is_file():
        return {"ok": True, "path": str(out_file), "cached": True, "duration": probe_seconds(out_file)}
    with tempfile.TemporaryDirectory(prefix="kural-manim-src-") as src:
        script = Path(src) / "scene.py"
        script.write_text(full)
        result = _render(script, scene, {}, out_file)
    if result.get("ok"):
        result["duration"] = probe_seconds(out_file)
    return result


def list_renders() -> list[dict[str, Any]]:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    return [{"path": str(p), "bytes": p.stat().st_size} for p in sorted(OUT_DIR.glob("*.mp4"))]


def cleanup(max_age_days: float = 7.0) -> list[str]:
    """Delete old renders. Only ever touches files inside OUT_DIR."""
    cutoff = time.time() - max_age_days * 86400
    removed = []
    for p in OUT_DIR.glob("*.mp4"):
        if p.stat().st_mtime < cutoff:
            p.unlink()
            removed.append(p.name)
    return removed


def main(argv: list[str]) -> int:
    if len(argv) >= 3 and argv[0] == "template":
        out = Path(argv[argv.index("--out") + 1]) if "--out" in argv else None
        params = json.loads(argv[2]) if len(argv) > 2 and not argv[2].startswith("--") else {}
        print(json.dumps(render_template(argv[1], params, out)))
        return 0
    if len(argv) >= 2 and argv[0] == "code":
        print(json.dumps(render_code(Path(argv[1]).read_text())))
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
