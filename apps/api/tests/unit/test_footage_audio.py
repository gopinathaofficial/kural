"""Footage export restores source audio and normalizes loudness."""

from __future__ import annotations

import subprocess
from pathlib import Path

from kural.edit.audio import finish_footage_audio
from kural.edit.schema import Edl, Segment
from kural.render.qa import _loudness


def _ffmpeg(args: list[str]) -> None:
    subprocess.check_call(
        ["ffmpeg", "-y", *args], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
    )


def test_finish_footage_audio_restores_source_level_and_normalizes(tmp_path: Path) -> None:
    src = tmp_path / "source.mp4"
    rendered = tmp_path / "rendered.mp4"
    _ffmpeg(
        [
            "-f",
            "lavfi",
            "-i",
            "color=c=blue:s=1920x1080:r=30:d=3",
            "-f",
            "lavfi",
            "-i",
            "sine=f=220:d=3",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-shortest",
            str(src),
        ]
    )
    _ffmpeg(
        [
            "-i",
            str(src),
            "-af",
            "volume=0.25",
            "-c:v",
            "copy",
            "-c:a",
            "aac",
            str(rendered),
        ]
    )
    source_loudness = _loudness(src)
    quiet_loudness = _loudness(rendered)
    assert source_loudness["integrated"] is not None
    assert quiet_loudness["integrated"] is not None
    assert float(quiet_loudness["integrated"]) < float(source_loudness["integrated"]) - 6
    edl = Edl(
        media_id="media-1",
        words=[],
        segments=[Segment(src_in=0.2, src_out=2.4)],
        output="16x9",
    )
    result = finish_footage_audio(src, rendered, edl)
    assert result["restored"] is True
    assert result["normalized"] is True
    finished = _loudness(rendered)
    assert finished["integrated"] is not None
    assert -18.0 <= float(finished["integrated"]) <= -12.0
    assert finished["true_peak"] is not None
    assert float(finished["true_peak"]) <= -1.0
