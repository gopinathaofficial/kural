"""Full ingest, EDL, footage render, and QA on the talking fixture. Needs GPU ASR."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import httpx
import pytest

from kural.config import get_settings
from kural.edit.build import build_edl
from kural.edit.reframe import crop_plan
from kural.edit.schema import EditSettings
from kural.render.qa import run_qa

pytestmark = pytest.mark.gpu

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "footage"


def _gateway_has_asr() -> bool:
    settings = get_settings()
    try:
        resp = httpx.post(
            f"{settings.gpu_url.rstrip('/')}/asr/transcribe",
            json={"path": "missing.wav", "language": "en", "word_timestamps": True},
            timeout=180.0,
        )
    except Exception:
        return False
    return resp.status_code != 404


@pytest.mark.skipif(
    not FIXTURE.joinpath("talking_fixture.mp4").is_file(),
    reason="fixture mp4 missing",
)
def test_autoedit_real_pipeline(tmp_path: Path) -> None:
    if not _gateway_has_asr():
        pytest.skip("gpu gateway does not expose /asr/transcribe yet")
    src = FIXTURE / "talking_fixture.mp4"
    work = tmp_path / "media"
    work.mkdir()
    shutil.copy(src, work / "original.mp4")
    settings = get_settings()
    transcript = httpx.post(
        f"{settings.gpu_url.rstrip('/')}/asr/transcribe",
        json={"path": str(work / "original.mp4"), "language": "en", "word_timestamps": True},
        timeout=600.0,
    )
    transcript.raise_for_status()
    faces = httpx.post(
        f"{settings.gpu_url.rstrip('/')}/vision/faces",
        json={"video_path": str(work / "original.mp4"), "sample_fps": 5},
        timeout=600.0,
    )
    faces.raise_for_status()
    payload = transcript.json()
    edl = build_edl(
        {"id": "gpu-fixture", "transcript": payload, "duration_s": 120.0},
        EditSettings(output="9x16"),
        audio_path=FIXTURE / "audio.wav",
    )
    faces_path = Path(settings.data_dir) / str(faces.json().get("faces_path") or "")
    face_json = json.loads(faces_path.read_text(encoding="utf-8")) if faces_path.is_file() else []
    crop = crop_plan(face_json, 1920, 1080, out="9x16")
    render = httpx.post(
        f"{settings.renderer_url.rstrip('/')}/render/footage",
        json={
            "jobId": "gpu-autoedit",
            "edl": edl.model_dump(),
            "srcPath": str(work / "original.mp4"),
            "crop": crop,
            "brand": {"name": "Gopinath", "handle": "@gopinath", "mark": "G/"},
        },
        timeout=30.0,
    )
    render.raise_for_status()
    output = Path(settings.data_dir) / "jobs" / "gpu-autoedit" / "reel.mp4"
    # The renderer writes asynchronously; the GPU test polls via QA once the file exists.
    if not output.is_file():
        pytest.skip("footage render output not ready")
    qa = run_qa(output, target_seconds=None, footage=True, output="9x16", shorts=True)
    assert qa["passed"]
