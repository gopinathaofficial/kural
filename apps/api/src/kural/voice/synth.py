"""Synthesize cloned narration for a reel into the renderer job directory."""

from __future__ import annotations

import json
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from kural.gpu.client import GpuClient
from kural.voice.lexicon import apply_lexicon
from kural.voice.tags import parse_tagged, strip_tags

DEFAULT_PARAMS: dict[str, dict[str, float]] = {
    "neutral": {"exaggeration": 0.45, "cfg_weight": 0.5, "temperature": 0.7, "speed": 1.0},
    "excited": {"exaggeration": 0.85, "cfg_weight": 0.35, "temperature": 0.85, "speed": 1.06},
    "curious": {"exaggeration": 0.6, "cfg_weight": 0.45, "temperature": 0.8, "speed": 1.0},
    "serious": {"exaggeration": 0.3, "cfg_weight": 0.6, "temperature": 0.6, "speed": 0.96},
    "playful": {"exaggeration": 0.75, "cfg_weight": 0.4, "temperature": 0.9, "speed": 1.04},
    "emphatic": {"exaggeration": 0.95, "cfg_weight": 0.3, "temperature": 0.8, "speed": 0.98},
}


@dataclass
class SynthResult:
    durations: dict[str, float]
    audio_mode: str
    word_timings_path: str | None


def _emotion_params(profile: dict[str, Any], emotion: str) -> dict[str, float]:
    stored = profile.get("emotion_params") if isinstance(profile, dict) else None
    base = dict(DEFAULT_PARAMS.get(emotion, DEFAULT_PARAMS["neutral"]))
    if isinstance(stored, dict) and isinstance(stored.get(emotion), dict):
        for key, value in stored[emotion].items():
            if key in base:
                base[key] = float(value)
    return base


def pick_reference(samples: list[dict[str, Any]], emotion: str) -> str | None:
    def score(sample: dict[str, Any]) -> float:
        qa = sample.get("qa") or {}
        if isinstance(qa, dict):
            return float(qa.get("score") or 0.0)
        return 0.0

    matching = [s for s in samples if s.get("emotion") == emotion and s.get("path")]
    pool = matching or [
        s for s in samples if s.get("emotion") == "neutral" and s.get("path")
    ]
    if not pool:
        return None
    pool.sort(key=score, reverse=True)
    return str(pool[0]["path"])


def _ffmpeg_concat(parts: list[Path], pauses_ms: list[int], dest: Path) -> float:
    dest.parent.mkdir(parents=True, exist_ok=True)
    work = dest.parent / f".{dest.stem}-parts"
    work.mkdir(parents=True, exist_ok=True)
    wavs: list[Path] = []
    for index, part in enumerate(parts):
        wavs.append(part)
        pause = pauses_ms[index] if index < len(pauses_ms) else 0
        if pause > 0:
            silence = work / f"pause-{index:03d}.wav"
            subprocess.run(
                [
                    "ffmpeg",
                    "-y",
                    "-f",
                    "lavfi",
                    "-i",
                    "anullsrc=r=44100:cl=mono",
                    "-t",
                    f"{pause / 1000:.3f}",
                    str(silence),
                ],
                check=True,
                capture_output=True,
            )
            wavs.append(silence)
    if len(wavs) == 1:
        concat_out = wavs[0]
    else:
        listing = work / "concat.txt"
        listing.write_text("".join(f"file '{path}'\n" for path in wavs), encoding="utf-8")
        concat_out = work / "concat.wav"
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-f",
                "concat",
                "-safe",
                "0",
                "-i",
                str(listing),
                "-c",
                "copy",
                str(concat_out),
            ],
            check=True,
            capture_output=True,
        )
    faded = work / "fade.wav"
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-i",
            str(concat_out),
            "-af",
            "afade=t=in:st=0:d=0.03,afade=t=out:st=0:d=0.03,loudnorm=I=-16:TP=-1.5:LRA=11",
            str(faded),
        ],
        check=True,
        capture_output=True,
    )
    dest.write_bytes(faded.read_bytes())
    probe = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(dest),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    return float(probe.stdout.strip() or 0.0)


async def synthesize_reel(
    profile: dict[str, Any],
    reel_doc: dict[str, Any],
    job_dir: str | Path,
    samples: list[dict[str, Any]] | None = None,
    client: GpuClient | None = None,
) -> SynthResult:
    engine = str(profile.get("engine") or "kokoro")
    if engine == "kokoro":
        return SynthResult(durations={}, audio_mode="tts", word_timings_path=None)

    gpu = client or GpuClient()
    root = Path(job_dir)
    audio_dir = root / "audio"
    audio_dir.mkdir(parents=True, exist_ok=True)
    sample_rows = samples or []
    lexicon = profile.get("lexicon")
    default_emotion = str(profile.get("default_emotion") or "neutral")
    durations: dict[str, float] = {}
    word_timings: dict[str, list[dict[str, Any]]] = {}

    scenes = reel_doc.get("scenes") if isinstance(reel_doc, dict) else None
    if not isinstance(scenes, list):
        raise ValueError("reel_doc.scenes is required")

    for scene in scenes:
        if not isinstance(scene, dict):
            continue
        narration = str(scene.get("narration") or "")
        if not narration.strip():
            continue
        scene_id = str(scene.get("id") or "scene")
        scene_emotion = str(scene.get("emotion") or default_emotion)
        spoken = apply_lexicon(narration, lexicon)
        segments = parse_tagged(spoken, default_emotion=scene_emotion)
        payload_segments: list[dict[str, Any]] = []
        pauses: list[int] = []
        display_parts: list[str] = []
        for segment in segments:
            params = _emotion_params(profile, segment.emotion)
            if segment.emphasis:
                params["exaggeration"] = min(1.0, params["exaggeration"] + 0.15)
            payload_segments.append(
                {
                    "text": segment.text,
                    "emotion": segment.emotion,
                    "ref_path": pick_reference(sample_rows, segment.emotion),
                    "params": params,
                }
            )
            pauses.append(segment.pause_ms)
            display_parts.append(segment.display)
        out_dir = audio_dir / f".{scene_id}-segs"
        result = await gpu.synthesize(profile, payload_segments, str(out_dir), priority=2)
        files = result.get("files") if isinstance(result, dict) else None
        part_paths: list[Path] = []
        if isinstance(files, list):
            for item in files:
                if isinstance(item, dict) and item.get("path"):
                    part_paths.append(Path(str(item["path"])))
        dest = audio_dir / f"{scene_id}.wav"
        if part_paths:
            try:
                duration = _ffmpeg_concat(part_paths, pauses, dest)
            except (subprocess.CalledProcessError, FileNotFoundError, OSError) as exc:
                raise RuntimeError(f"Incomplete audio assembly for {scene_id}") from exc
        else:
            raise RuntimeError(f"Voice synthesis produced no audio for {scene_id}")
        durations[scene_id] = duration
        display = strip_tags(narration) or " ".join(display_parts)
        aligned = await gpu.align(str(dest), display)
        words_raw = aligned.get("words") if isinstance(aligned, dict) else None
        if not words_raw:
            word_timings[scene_id] = []
            durations[scene_id] = duration
            continue
        words: list[dict[str, Any]] = []
        if isinstance(words_raw, list):
            for item in words_raw:
                if not isinstance(item, dict):
                    continue
                words.append(
                    {
                        "word": str(item.get("word") or item.get("w") or ""),
                        "start": float(item.get("start") or 0.0),
                        "end": float(item.get("end") or 0.0),
                    }
                )
        word_timings[scene_id] = words

    timings_path = root / "word-timings.json"
    timings_path.write_text(json.dumps(word_timings, indent=2) + "\n", encoding="utf-8")
    return SynthResult(
        durations=durations,
        audio_mode="prebuilt",
        word_timings_path=str(timings_path),
    )
