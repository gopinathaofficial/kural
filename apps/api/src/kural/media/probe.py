"""ffprobe helpers for media ingest."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any


def probe_media(path: Path) -> dict[str, Any]:
    cmd = [
        "ffprobe",
        "-v",
        "error",
        "-show_streams",
        "-show_format",
        "-of",
        "json",
        str(path),
    ]
    raw = subprocess.check_output(cmd, text=True)
    payload = json.loads(raw)
    video: dict[str, Any] = next(
        (s for s in payload.get("streams", []) if s.get("codec_type") == "video"), {}
    )
    audio: dict[str, Any] = next(
        (s for s in payload.get("streams", []) if s.get("codec_type") == "audio"), {}
    )
    duration = float(payload.get("format", {}).get("duration") or video.get("duration") or 0.0)
    fps = _fps(str(video.get("avg_frame_rate") or video.get("r_frame_rate") or "0/1"))
    rotate = 0
    tags = video.get("tags") or {}
    if isinstance(tags, dict) and tags.get("rotate"):
        try:
            rotate = int(tags["rotate"])
        except ValueError:
            rotate = 0
    return {
        "width": int(video.get("width") or 0),
        "height": int(video.get("height") or 0),
        "fps": fps,
        "duration": duration,
        "vcodec": video.get("codec_name"),
        "acodec": audio.get("codec_name"),
        "rotation": rotate,
        "streams": [
            {"codec_type": s.get("codec_type"), "codec_name": s.get("codec_name")}
            for s in payload.get("streams", [])
        ],
    }


def _fps(value: str) -> float:
    if "/" in value:
        num, den = value.split("/", 1)
        try:
            return float(num) / float(den) if float(den) else 0.0
        except ValueError:
            return 0.0
    try:
        return float(value)
    except ValueError:
        return 0.0


def run_ffmpeg(args: list[str]) -> None:
    subprocess.check_call(
        ["ffmpeg", "-y", *args],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
