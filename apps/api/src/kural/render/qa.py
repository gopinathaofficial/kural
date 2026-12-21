"""QA checks for a rendered reel: probe, loudness, captions, layout."""

from __future__ import annotations

import itertools
import json
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

MAX_BYTES = 100 * 1024 * 1024
TARGET_LUFS = -16.0
TARGET_LUFS_MIN = -18.0
TARGET_LUFS_MAX = -12.0
TRUE_PEAK_MAX = -1.0
TARGET_TRUE_PEAK = -1.5
LIMITER_CEILING = 0.84  # ~-1.5 dBFS
MAX_CAPTION_GAP_S = 0.6


def run_qa(
    mp4_path: Path,
    *,
    target_seconds: float | None,
    timeline_path: Path | None = None,
    stills: list[Path] | None = None,
    footage: bool = False,
    output: str = "9x16",
    shorts: bool = False,
) -> dict[str, Any]:
    checks: list[dict[str, Any]] = []
    probe = _probe(mp4_path)
    checks.extend(
        _probe_checks(
            probe,
            mp4_path,
            target_seconds,
            footage=footage,
            output=output,
            shorts=shorts,
        )
    )

    loudness = _loudness(mp4_path)
    loud_ok = _loudness_ok(loudness)
    if not loud_ok and mp4_path.is_file():
        normalized = _normalize(mp4_path)
        if normalized:
            loudness = _loudness(mp4_path)
            loud_ok = _loudness_ok(loudness)
            checks.append(
                {
                    "name": "loudnorm_retry",
                    "passed": loud_ok,
                    "detail": "normalized once toward -16 LUFS",
                }
            )
    checks.append(
        {
            "name": "loudness",
            "passed": loud_ok,
            "detail": (
                f"I={loudness.get('integrated')} LUFS, peak={loudness.get('true_peak')} dBTP"
            ),
        }
    )

    timeline = _load_timeline(timeline_path or mp4_path.with_name("timeline.json"))
    if footage and timeline is None:
        checks.append({"name": "captions", "passed": True, "detail": "footage captions optional"})
    else:
        checks.append(_caption_check(timeline))
    if footage:
        checks.append({"name": "layout", "passed": True, "detail": "footage layout skipped"})
    else:
        checks.append(_layout_check(mp4_path, stills))

    if timeline and _has_visuals(timeline):
        checks.extend(_visual_checks(mp4_path, stills))

    passed = all(bool(item["passed"]) for item in checks)
    return {"passed": passed, "checks": checks, "probe": probe, "loudness": loudness}


def _has_visuals(timeline: dict[str, Any]) -> bool:
    return any(isinstance(s, dict) and s.get("visual") for s in timeline.get("scenes", []))


def _visual_checks(mp4_path: Path, stills: list[Path] | None) -> list[dict[str, Any]]:
    from kural.visuals.qa import check_stills

    frames = list(stills or []) or _extract_stills(mp4_path)
    return [check_stills(frames)] if frames else []


def _probe(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {"error": f"missing file {path}"}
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
    try:
        raw = subprocess.check_output(cmd, text=True)
    except (subprocess.CalledProcessError, FileNotFoundError) as exc:
        return {"error": str(exc)}
    payload = json.loads(raw)
    video: dict[str, Any] = next(
        (s for s in payload.get("streams", []) if s.get("codec_type") == "video"), {}
    )
    audio: dict[str, Any] = next(
        (s for s in payload.get("streams", []) if s.get("codec_type") == "audio"), {}
    )
    fps = _fps(video.get("avg_frame_rate") or video.get("r_frame_rate") or "0/1")
    duration = float(payload.get("format", {}).get("duration") or video.get("duration") or 0.0)
    return {
        "width": int(video.get("width") or 0),
        "height": int(video.get("height") or 0),
        "fps": fps,
        "vcodec": video.get("codec_name"),
        "acodec": audio.get("codec_name"),
        "duration": duration,
        "size": path.stat().st_size,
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


def _expected_size(output: str) -> tuple[int, int]:
    if output == "16x9":
        return 1920, 1080
    if output == "1x1":
        return 1080, 1080
    return 1080, 1920


def _probe_checks(
    probe: dict[str, Any],
    path: Path,
    target_seconds: float | None,
    *,
    footage: bool = False,
    output: str = "9x16",
    shorts: bool = False,
) -> list[dict[str, Any]]:
    if probe.get("error"):
        return [{"name": "ffprobe", "passed": False, "detail": str(probe["error"])}]
    expect_w, expect_h = _expected_size(output if footage else "9x16")
    width_ok = probe.get("width") == expect_w and probe.get("height") == expect_h
    fps_ok = abs(float(probe.get("fps") or 0) - 30.0) < 0.2
    codec_ok = probe.get("vcodec") == "h264" and probe.get("acodec") == "aac"
    duration = float(probe.get("duration") or 0)
    if target_seconds is None:
        cap = 90.0 if (footage and output == "9x16" and shorts) else None
        duration_ok = duration > 0 and (cap is None or duration <= cap)
        detail = f"{duration:.2f}s footage" + (f" cap {cap:.0f}s" if cap else "")
    else:
        low = target_seconds * 0.75
        high = min(90.0, target_seconds * 1.25)
        duration_ok = low <= duration <= high and duration <= 90.0
        detail = f"{duration:.2f}s target {target_seconds}s band {low:.2f}-{high:.2f}"
    size_ok = path.is_file() and path.stat().st_size < MAX_BYTES
    return [
        {
            "name": "resolution",
            "passed": width_ok,
            "detail": f"{probe.get('width')}x{probe.get('height')}",
        },
        {"name": "fps", "passed": fps_ok, "detail": str(probe.get("fps"))},
        {
            "name": "codecs",
            "passed": codec_ok,
            "detail": f"{probe.get('vcodec')}+{probe.get('acodec')}",
        },
        {
            "name": "duration",
            "passed": duration_ok,
            "detail": detail,
        },
        {
            "name": "size",
            "passed": size_ok,
            "detail": f"{path.stat().st_size if path.is_file() else 0} bytes",
        },
    ]


def _loudness(path: Path) -> dict[str, float | None]:
    cmd = [
        "ffmpeg",
        "-i",
        str(path),
        "-af",
        "ebur128=peak=true",
        "-f",
        "null",
        "-",
    ]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    except FileNotFoundError:
        return {"integrated": None, "true_peak": None}
    text = proc.stderr
    integrated = _last_float(r"I:\s+(-?[\d.]+)\s+LUFS", text)
    peak = _last_float(r"Peak:\s+(-?[\d.]+)\s+dBFS", text)
    if peak is None:
        peak = _last_float(r"True peak:\s+(-?[\d.]+)", text)
    return {"integrated": integrated, "true_peak": peak}


def _last_float(pattern: str, text: str) -> float | None:
    matches = re.findall(pattern, text)
    if not matches:
        return None
    try:
        return float(matches[-1])
    except ValueError:
        return None


def _loudness_ok(loudness: dict[str, float | None]) -> bool:
    integrated = loudness.get("integrated")
    peak = loudness.get("true_peak")
    if integrated is None or peak is None:
        return False
    return TARGET_LUFS_MIN <= integrated <= TARGET_LUFS_MAX and peak <= TRUE_PEAK_MAX


def normalize_loudness(path: Path) -> bool:
    """Raise or lower integrated loudness toward -16 LUFS.

    Debian ffmpeg 5.1's one-pass loudnorm undershoots and can even quiet a short
    clip further, so this measures EBU R128 and applies gain plus a limiter.
    """
    return _normalize(path)


def _normalize(path: Path) -> bool:
    loudness = _loudness(path)
    integrated = loudness.get("integrated")
    if integrated is None:
        return False
    gain = TARGET_LUFS - float(integrated)
    tmp = path.with_suffix(".loudnorm.mp4")
    filters = f"volume={gain:.2f}dB,alimiter=limit={LIMITER_CEILING}:level=disabled"
    cmd = [
        "ffmpeg",
        "-y",
        "-i",
        str(path),
        "-af",
        filters,
        "-c:v",
        "copy",
        "-c:a",
        "aac",
        str(tmp),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if proc.returncode != 0 or not tmp.is_file():
        if tmp.exists():
            tmp.unlink()
        return False
    shutil.move(str(tmp), str(path))
    return True


def _load_timeline(path: Path) -> dict[str, Any] | None:
    if not path.is_file():
        return None
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    return payload if isinstance(payload, dict) else None


def _caption_check(timeline: dict[str, Any] | None) -> dict[str, Any]:
    if timeline is None:
        return {"name": "captions", "passed": False, "detail": "timeline.json missing"}
    scenes = timeline.get("scenes") or []
    chunks = timeline.get("chunks") or []
    narrated = [
        scene
        for scene in scenes
        if isinstance(scene, dict) and str(scene.get("narration") or "").strip()
    ]
    if not chunks:
        return {"name": "captions", "passed": False, "detail": "no caption chunks"}
    missing: list[str] = []
    for scene in narrated:
        start = float(scene.get("start") or 0)
        end = start + float(scene.get("duration") or 0)
        covered = any(
            isinstance(chunk, dict)
            and float(chunk.get("end") or 0) > start
            and float(chunk.get("start") or 0) < end
            for chunk in chunks
        )
        if not covered:
            missing.append(str(scene.get("id") or "?"))
    ordered = sorted(
        (chunk for chunk in chunks if isinstance(chunk, dict)),
        key=lambda item: float(item.get("start") or 0),
    )
    gap = 0.0
    for prev, nxt in itertools.pairwise(ordered):
        gap = max(gap, float(nxt.get("start") or 0) - float(prev.get("end") or 0))
    passed = not missing and gap <= MAX_CAPTION_GAP_S
    detail = "ok" if passed else f"missing={missing} max_gap={gap:.2f}s"
    return {"name": "captions", "passed": passed, "detail": detail}


def _layout_check(mp4_path: Path, stills: list[Path] | None) -> dict[str, Any]:
    frames = list(stills or [])
    if not frames:
        frames = _extract_stills(mp4_path)
    if not frames:
        return {"name": "layout", "passed": True, "detail": "skipped; no stills"}
    problems: list[str] = []
    for frame in frames:
        issue = _caption_band_issue(frame)
        if issue:
            problems.append(f"{frame.name}: {issue}")
    return {
        "name": "layout",
        "passed": not problems,
        "detail": "ok" if not problems else "; ".join(problems),
    }


def _extract_stills(mp4_path: Path) -> list[Path]:
    if not mp4_path.is_file():
        return []
    out_dir = mp4_path.parent / "qa-stills"
    out_dir.mkdir(parents=True, exist_ok=True)
    probe = _probe(mp4_path)
    duration = float(probe.get("duration") or 0)
    if duration <= 0:
        return []
    paths: list[Path] = []
    for index, frac in enumerate((0.1, 0.3, 0.5, 0.7, 0.85, 0.95)):
        stamp = max(0.0, duration * frac)
        dest = out_dir / f"f-{index}.png"
        cmd = [
            "ffmpeg",
            "-y",
            "-ss",
            f"{stamp:.2f}",
            "-i",
            str(mp4_path),
            "-frames:v",
            "1",
            str(dest),
        ]
        proc = subprocess.run(cmd, capture_output=True, check=False)
        if proc.returncode == 0 and dest.is_file():
            paths.append(dest)
    return paths


def _caption_band_issue(path: Path) -> str | None:
    raw = path.with_suffix(".rgb")
    cmd = [
        "ffmpeg",
        "-v",
        "error",
        "-y",
        "-i",
        str(path),
        "-f",
        "rawvideo",
        "-pix_fmt",
        "rgb24",
        str(raw),
    ]
    proc = subprocess.run(cmd, capture_output=True, check=False)
    if proc.returncode != 0 or not raw.is_file():
        return None
    data = raw.read_bytes()
    raw.unlink(missing_ok=True)
    width, height = 1080, 1920
    if len(data) != width * height * 3:
        return f"unexpected still size {len(data)}"
    # Caption band sits near the bottom. Content should stay inside the side margins.
    # Detect ink against the local background so dark-theme reels are not treated as overflow.
    y0, y1 = 1600, 1860
    samples: list[float] = []
    for y in range(y0, y1, 4):
        row = y * width * 3
        for x in range(0, width, 8):
            i = row + x * 3
            samples.append(0.2126 * data[i] + 0.7152 * data[i + 1] + 0.0722 * data[i + 2])
    samples.sort()
    background = samples[len(samples) // 2] if samples else 255.0
    min_x, max_x = width, -1
    for y in range(y0, y1):
        row = y * width * 3
        for x in range(width):
            i = row + x * 3
            lum = 0.2126 * data[i] + 0.7152 * data[i + 1] + 0.0722 * data[i + 2]
            if abs(lum - background) >= 36:
                min_x = min(min_x, x)
                max_x = max(max_x, x)
    if max_x < 0:
        return None
    if min_x < 24 or max_x > width - 24:
        return f"caption band content x={min_x}..{max_x}"
    return None
