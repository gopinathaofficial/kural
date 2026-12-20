"""Rebuild footage audio from the source clip and normalize export loudness."""

from __future__ import annotations

import subprocess
from pathlib import Path

from kural.edit.schema import Edl
from kural.render.qa import normalize_loudness


def restore_source_audio(src: Path, output: Path, edl: Edl) -> bool:
    """Replace Remotion's mixed audio with the original EDL cuts.

    Footage renders were dropping source level by about 8 LU. Reconstructing the
    kept segments from the source file preserves the recorded loudness before QA
    normalization.
    """
    if not src.is_file() or not output.is_file() or not edl.segments:
        return False
    work = output.parent / "audio-rebuild"
    work.mkdir(parents=True, exist_ok=True)
    rebuilt = work / "source.wav"
    muxed = work / "muxed.mp4"
    parts: list[str] = []
    labels: list[str] = []
    for index, segment in enumerate(edl.segments):
        start = max(0.0, float(segment.src_in))
        end = max(start + 0.04, float(segment.src_out))
        label = f"a{index}"
        parts.append(f"[0:a]atrim={start:.3f}:{end:.3f},asetpts=PTS-STARTPTS[{label}]")
        labels.append(f"[{label}]")
    concat = "".join(labels) + f"concat=n={len(labels)}:v=0:a=1[a]"
    extract = [
        "ffmpeg",
        "-y",
        "-i",
        str(src),
        "-filter_complex",
        ";".join([*parts, concat]),
        "-map",
        "[a]",
        str(rebuilt),
    ]
    extracted = subprocess.run(extract, capture_output=True, text=True, check=False)
    if extracted.returncode != 0 or not rebuilt.is_file():
        return False
    mux = [
        "ffmpeg",
        "-y",
        "-i",
        str(output),
        "-i",
        str(rebuilt),
        "-map",
        "0:v:0",
        "-map",
        "1:a:0",
        "-c:v",
        "copy",
        "-c:a",
        "aac",
        "-shortest",
        str(muxed),
    ]
    muxed_proc = subprocess.run(mux, capture_output=True, text=True, check=False)
    if muxed_proc.returncode != 0 or not muxed.is_file():
        return False
    muxed.replace(output)
    return True


def finish_footage_audio(src: Path, output: Path, edl: Edl) -> dict[str, bool]:
    restored = restore_source_audio(src, output, edl)
    normalized = normalize_loudness(output) if output.is_file() else False
    return {"restored": restored, "normalized": normalized}
