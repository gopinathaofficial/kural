#!/usr/bin/env python3
"""Kural Manim MCP server (stdio).

Renders 3Blue1Brown-style clips (1080x1920 portrait mp4) for use as reel backdrops. Run it with the Python of
an environment that has `manim` and `mcp` installed. Safer than community Manim MCPs: scene code is checked
(imports, file/process/network access) before it runs, renders have a timeout, nothing opens a preview window,
and cleanup can only delete files inside the output folder.
"""

from __future__ import annotations

import json
from typing import Any

from mcp.server.fastmcp import FastMCP

import runner

mcp = FastMCP("kural-manim")


@mcp.tool()
def list_templates() -> str:
    """List parametric Manim templates and their parameters."""
    return json.dumps(
        {
            "descent": {"lr": "learning rate 0.02-1.6 (0.3 converges, 1.3 overshoots)", "start": "float", "steps": "int", "label": "str"},
            "network_flow": {"layers": "e.g. [3,5,5,2]", "direction": "forward | backward"},
        }
    )


@mcp.tool()
def render_template(name: str, params: dict[str, Any] | None = None) -> str:
    """Render a template to a 1080x1920 mp4. Returns JSON with the file path and duration (cached by params)."""
    return json.dumps(runner.render_template(name, params or {}))


@mcp.tool()
def render_manim(code: str, scene: str | None = None) -> str:
    """Render your own Manim scene (Scene subclass, portrait 9x16 frame, no LaTeX: use Text, not MathTex).

    Only manim, numpy, math, random, colorsys, itertools, functools, typing and json may be imported. File,
    process and network access is rejected. Returns JSON with the mp4 path or the error.
    """
    return json.dumps(runner.render_code(code, scene))


@mcp.tool()
def list_renders() -> str:
    """List rendered clips in the output folder."""
    return json.dumps(runner.list_renders())


@mcp.tool()
def cleanup_old_renders(max_age_days: float = 7.0) -> str:
    """Delete renders older than max_age_days. Only files inside the output folder can be removed."""
    return json.dumps(runner.cleanup(max_age_days))


if __name__ == "__main__":
    mcp.run(transport="stdio")
