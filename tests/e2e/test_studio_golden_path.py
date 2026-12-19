"""Golden-path studio e2e against a live compose stack."""

from __future__ import annotations

import io
import math
import os
import struct
import time
import wave
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx
import pytest

pytestmark = pytest.mark.e2e

TIMEOUT_S = 40 * 60
FORMATS = ["reel", "carousel", "image_post", "thread", "linkedin", "yt_long", "blog"]
REPO = Path(__file__).resolve().parents[2]
FOOTAGE = REPO / "apps" / "api" / "tests" / "fixtures" / "footage" / "talking_fixture.mp4"
CONSENT = "This is my own voice and I consent to cloning it locally."


def _wait(predicate, timeout: float = TIMEOUT_S, interval: float = 3.0) -> Any:
    deadline = time.time() + timeout
    last: Any = None
    while time.time() < deadline:
        try:
            last = predicate()
        except httpx.HTTPError as exc:
            last = str(exc)
            time.sleep(interval)
            continue
        if last:
            return last
        time.sleep(interval)
    raise AssertionError(f"timed out; last={last!r}")


def _wav_bytes(seconds: float = 1.2, freq: float = 180.0) -> bytes:
    rate = 24000
    buf = io.BytesIO()
    with wave.open(buf, "w") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(rate)
        frames = bytearray()
        for index in range(int(rate * seconds)):
            sample = 0.2 * math.sin(2 * math.pi * freq * index / rate)
            frames.extend(struct.pack("<h", int(sample * 32767)))
        handle.writeframes(bytes(frames))
    return buf.getvalue()


def test_studio_golden_path(api: httpx.Client) -> None:
    scan = api.post("/api/radar/scan", json={})
    scan.raise_for_status()
    ideas = api.get("/api/ideas")
    ideas.raise_for_status()
    idea_rows = ideas.json()
    assert len(idea_rows) >= 10, idea_rows

    top = sorted(
        idea_rows,
        key=lambda row: float((row.get("score") or {}).get("total") or 0),
        reverse=True,
    )[0]
    created = api.post(f"/api/ideas/{top['id']}/project", json={"formats": FORMATS})
    created.raise_for_status()
    project_id = created.json()["project_id"]
    run_id = created.json()["run_id"]

    def research_ready() -> dict[str, Any] | None:
        detail = api.get(f"/api/runs/{run_id}")
        detail.raise_for_status()
        payload = detail.json()
        sources = payload.get("sources") or []
        types = {str(item.get("source_type") or item.get("domain") or "") for item in sources}
        if len(sources) >= 8 and len({item for item in types if item}) >= 4:
            return payload
        if payload.get("status") in {"failed"}:
            raise AssertionError(payload)
        return None

    _wait(research_ready)

    def pack_ready() -> dict[str, Any] | None:
        project = api.get(f"/api/projects/{project_id}")
        project.raise_for_status()
        payload = project.json()
        assets = payload.get("assets") or []
        kinds = {item.get("kind") for item in assets}
        if set(FORMATS) <= kinds:
            return payload
        if payload.get("status") == "failed":
            raise AssertionError(payload)
        return None

    project = _wait(pack_ready)
    assets = {item["kind"]: item for item in project["assets"]}
    for kind in FORMATS:
        assert assets[kind]["id"]
        doc = assets[kind].get("doc") or {}
        assert doc, kind

    profile = api.post(
        "/api/voice/profiles",
        json={
            "name": "Golden Path",
            "engine": "chatterbox",
            "consent": {"name": "Gopinath", "statement": CONSENT},
        },
    )
    profile.raise_for_status()
    profile_id = profile.json()["id"]
    emotions = ["neutral", "excited", "curious", "serious", "playful", "emphatic"]
    for index, emotion in enumerate(emotions):
        upload = api.post(
            f"/api/voice/profiles/{profile_id}/samples",
            data={"emotion": emotion, "prompt_text": f"clip {index}"},
            files={"file": (f"{emotion}.wav", _wav_bytes(freq=160 + index * 12), "audio/wav")},
        )
        upload.raise_for_status()
    patched = api.patch(f"/api/voice/profiles/{profile_id}", json={"is_default": True})
    patched.raise_for_status()

    reel_id = assets["reel"]["id"]
    render = api.post(f"/api/assets/{reel_id}/render")
    render.raise_for_status()
    job_id = render.json()["job_id"]

    def reel_done() -> dict[str, Any] | None:
        job = api.get(f"/api/jobs/{job_id}")
        job.raise_for_status()
        payload = job.json()
        if payload.get("status") == "done":
            return payload
        if payload.get("status") == "error":
            raise AssertionError(payload)
        return None

    _wait(reel_done, timeout=20 * 60)
    run_detail = api.get(f"/api/runs/{run_id}").json()
    renders = run_detail.get("renders") or []
    scripts = run_detail.get("scripts") or []
    reel_doc = (scripts[-1].get("reel_doc") or {}) if scripts else {}
    meta = reel_doc.get("meta") or {}
    if renders:
        timeline = api.get(f"/api/renders/{renders[-1]['id']}/timeline")
        if timeline.status_code == 200:
            meta = (timeline.json().get("meta") or meta)
        qa = renders[-1].get("qa") or {}
        if qa:
            assert qa.get("passed") is True, qa
    assert meta.get("audioMode") == "prebuilt", meta

    fake_gpu = os.environ.get("KURAL_FAKE_GPU", "0") == "1"
    if not fake_gpu and renders:
        render_id = renders[-1]["id"]
        timeline = api.get(f"/api/renders/{render_id}/timeline")
        if timeline.status_code == 200:
            payload = timeline.json()
            drift_ms = _caption_drift_ms(payload)
            if drift_ms is not None:
                assert drift_ms <= 120, drift_ms

    assert FOOTAGE.is_file(), FOOTAGE
    raw = FOOTAGE.read_bytes()
    start = api.post(
        "/api/media/uploads",
        json={"filename": "talking_fixture.mp4", "size": len(raw), "mime": "video/mp4"},
    )
    start.raise_for_status()
    upload_id = start.json()["upload_id"]
    chunk = api.put(f"/api/media/uploads/{upload_id}/0", content=raw)
    chunk.raise_for_status()
    complete = api.post(f"/api/media/uploads/{upload_id}/complete")
    complete.raise_for_status()
    media_id = complete.json()["id"]

    def media_ready() -> dict[str, Any] | None:
        row = api.get(f"/api/media/{media_id}")
        if row.status_code != 200:
            return None
        payload = row.json()
        if payload.get("transcript") and payload.get("proxy_path"):
            return payload
        return None

    _wait(media_ready, timeout=15 * 60)
    edit = api.post("/api/edits", json={"media_id": media_id, "output": "9x16"})
    edit.raise_for_status()
    edit_id = edit.json()["id"]
    footage_render = api.post(f"/api/edits/{edit_id}/render")
    footage_render.raise_for_status()
    footage_job = footage_render.json()["job_id"]

    def footage_done() -> dict[str, Any] | None:
        job = api.get(f"/api/jobs/{footage_job}")
        job.raise_for_status()
        payload = job.json()
        if payload.get("status") == "done":
            return payload
        if payload.get("status") == "error":
            raise AssertionError(payload)
        return None

    _wait(footage_done, timeout=15 * 60)
    edit_row = api.get(f"/api/edits/{edit_id}").json()
    assert edit_row.get("status") in {"done", "rendered", "ready", "draft"} or edit_row.get("output_path")

    carousel_id = assets["carousel"]["id"]
    car_render = api.post(f"/api/assets/{carousel_id}/render")
    car_render.raise_for_status()
    car_job = car_render.json()["job_id"]

    def carousel_done() -> dict[str, Any] | None:
        job = api.get(f"/api/jobs/{car_job}")
        job.raise_for_status()
        payload = job.json()
        if payload.get("status") == "done":
            return payload
        if payload.get("status") == "error":
            raise AssertionError(payload)
        return None

    _wait(carousel_done, timeout=10 * 60)
    carousel = api.get(f"/api/assets/{carousel_id}").json()
    files = carousel.get("files") or []
    pngs = [item for item in files if str(item.get("path") or "").endswith(".png")]
    pdfs = [item for item in files if str(item.get("path") or "").endswith(".pdf")]
    slides = ((carousel.get("doc") or {}).get("slides")) or []
    assert len(pngs) == len(slides) or len(pngs) >= 3
    assert pdfs, files

    for asset in project["assets"]:
        approved = api.post(f"/api/assets/{asset['id']}/approve")
        approved.raise_for_status()

    week_start = datetime.now(UTC).replace(hour=0, minute=0, second=0, microsecond=0)
    filled = api.post("/api/calendar/autofill", json={"week_start": week_start.isoformat()})
    filled.raise_for_status()
    scheduled_ids = filled.json().get("scheduled") or []
    assert len(scheduled_ids) >= 6, scheduled_ids
    queue = api.get("/api/queue").json()
    platforms = {row.get("platform") for row in queue if row.get("id") in set(scheduled_ids)}
    assert len(platforms) >= 4, platforms

    for post_id in scheduled_ids:
        published = api.post(f"/api/posts/{post_id}/publish-now")
        published.raise_for_status()
    queue = api.get("/api/queue").json()
    dry = [row for row in queue if str(row.get("external_id") or "").startswith("dry-")]
    assert dry, queue
    dry_keys = {(row.get("platform"), row.get("format")) for row in dry}
    assert len(dry_keys) >= 4

    synced = api.post("/api/analytics/sync")
    synced.raise_for_status()
    insights = api.post("/api/analytics/insights")
    insights.raise_for_status()
    assert insights.json().get("summary")

    inbox = api.post("/api/inbox/sync")
    inbox.raise_for_status()
    comments = api.get("/api/inbox").json()
    assert len(comments) >= 3, comments
    drafted = 0
    for comment in comments[:3]:
        draft = api.post(f"/api/inbox/{comment['id']}/draft")
        draft.raise_for_status()
        drafted += 1
    assert drafted >= 3
    first = comments[0]["id"]
    approved = api.patch(f"/api/inbox/{first}", json={"reply_status": "approved"})
    approved.raise_for_status()
    sent = api.post(f"/api/inbox/{first}/send")
    sent.raise_for_status()

    with api.stream(
        "POST",
        "/api/copilot/chat",
        json={"message": "Create a carousel about CAP theorem and schedule it for next Tuesday 7pm IST"},
    ) as stream:
        body = "".join(stream.iter_text())
    assert "schedule" in body.lower() or "carousel" in body.lower() or "tool_result" in body


def _caption_drift_ms(timeline: dict[str, Any]) -> float | None:
    scenes = timeline.get("scenes") or timeline.get("captions") or []
    drifts: list[float] = []
    if isinstance(scenes, list):
        for scene in scenes:
            words = scene.get("words") or scene.get("captions") or []
            if not isinstance(words, list):
                continue
            for word in words:
                start = word.get("start")
                expected = word.get("expected") or word.get("aligned")
                if isinstance(start, (int, float)) and isinstance(expected, (int, float)):
                    drifts.append(abs(float(start) - float(expected)) * 1000)
    return max(drifts) if drifts else None
