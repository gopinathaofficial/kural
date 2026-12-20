"""QA rejects a wrong-resolution file and normalizes a quiet one."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

from kural.render.qa import run_qa


def _ffmpeg(args: list[str]) -> None:
    subprocess.check_call(
        ["ffmpeg", "-y", *args], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
    )


def _timeline(path: Path, duration: float) -> None:
    payload = {
        "scenes": [
            {"id": "title", "narration": "hello world", "start": 0.0, "duration": duration},
        ],
        "chunks": [{"text": "hello world", "start": 0.0, "end": duration}],
    }
    path.write_text(json.dumps(payload), encoding="utf-8")


def test_wrong_resolution_fails_qa(tmp_path: Path) -> None:
    mp4 = tmp_path / "bad.mp4"
    _ffmpeg(
        [
            "-f",
            "lavfi",
            "-i",
            "color=c=white:s=640x360:r=30:d=4",
            "-f",
            "lavfi",
            "-i",
            "sine=f=440:d=4",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-shortest",
            str(mp4),
        ]
    )
    _timeline(tmp_path / "timeline.json", 4.0)
    report = run_qa(mp4, target_seconds=4, timeline_path=tmp_path / "timeline.json")
    assert report["passed"] is False
    names = {item["name"]: item for item in report["checks"]}
    assert names["resolution"]["passed"] is False


def test_quiet_file_is_normalized_and_rechecked(tmp_path: Path) -> None:
    mp4 = tmp_path / "quiet.mp4"
    _ffmpeg(
        [
            "-f",
            "lavfi",
            "-i",
            "color=c=white:s=1080x1920:r=30:d=4",
            "-f",
            "lavfi",
            "-i",
            "sine=f=440:d=4",
            "-af",
            "volume=0.05",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-shortest",
            str(mp4),
        ]
    )
    _timeline(tmp_path / "timeline.json", 4.0)
    report = run_qa(mp4, target_seconds=4, timeline_path=tmp_path / "timeline.json")
    names = {item["name"]: item for item in report["checks"]}
    assert "loudnorm_retry" in names
    assert names["resolution"]["passed"] is True
    assert names["loudness"]["passed"] is True
    assert report["passed"] is True
    integrated = report["loudness"]["integrated"]
    assert integrated is not None
    assert -18.0 <= float(integrated) <= -12.0


def test_m6_quiet_footage_level_is_normalized(tmp_path: Path) -> None:
    mp4 = tmp_path / "footage-quiet.mp4"
    _ffmpeg(
        [
            "-f",
            "lavfi",
            "-i",
            "color=c=white:s=1920x1080:r=30:d=3",
            "-f",
            "lavfi",
            "-i",
            "sine=f=180:d=3",
            "-af",
            "volume=0.02",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-shortest",
            str(mp4),
        ]
    )
    report = run_qa(mp4, target_seconds=None, footage=True, output="16x9")
    names = {item["name"]: item for item in report["checks"]}
    assert "loudnorm_retry" in names
    assert names["loudness"]["passed"] is True
    integrated = report["loudness"]["integrated"]
    peak = report["loudness"]["true_peak"]
    assert integrated is not None and -18.0 <= float(integrated) <= -12.0
    assert peak is not None and float(peak) <= -1.0


def test_dark_theme_caption_band_is_not_treated_as_overflow(tmp_path: Path) -> None:
    mp4 = tmp_path / "dark.mp4"
    _ffmpeg(
        [
            "-f",
            "lavfi",
            "-i",
            "color=c=0x0b1020:s=1080x1920:r=30:d=4",
            "-f",
            "lavfi",
            "-i",
            "sine=f=440:d=4",
            "-vf",
            "drawtext=text='One space':x=(w-text_w)/2:y=1700:fontsize=64:fontcolor=white",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-shortest",
            str(mp4),
        ]
    )
    _timeline(tmp_path / "timeline.json", 4.0)
    report = run_qa(mp4, target_seconds=4, timeline_path=tmp_path / "timeline.json")
    names = {item["name"]: item for item in report["checks"]}
    assert names["layout"]["passed"] is True, names["layout"]
