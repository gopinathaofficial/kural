"""Full loop against a live compose stack."""

from __future__ import annotations

import time
from typing import Any

import httpx
import pytest

from kural.reel.schema import ReelDoc

pytestmark = pytest.mark.e2e

TIMEOUT_S = 30 * 60


def _wait_status(api: httpx.Client, run_id: str, wanted: set[str]) -> dict[str, Any]:
    deadline = time.time() + TIMEOUT_S
    last: dict[str, Any] = {}
    while time.time() < deadline:
        resp = api.get(f"/api/runs/{run_id}")
        resp.raise_for_status()
        last = resp.json()
        if str(last.get("status") or "") in wanted:
            return last
        time.sleep(3)
    raise AssertionError(f"run {run_id} status {last.get('status')} not in {wanted}")


def test_full_loop_auto_approve_dry_run(api: httpx.Client) -> None:
    created = api.post(
        "/api/runs",
        json={
            "topic": "How does a hash map work",
            "audience": "intermediate",
            "angle": "mental model",
            "target_seconds": 45,
            "auto_approve": True,
        },
    )
    created.raise_for_status()
    run_id = created.json()["run_id"]
    detail = _wait_status(api, run_id, {"done", "failed"})
    assert detail["status"] == "done", detail.get("error")
    report = detail.get("report") or {}
    sources = detail.get("sources") or []
    assert len(sources) >= 6
    facts = report.get("key_facts") or []
    assert all(fact.get("support") != "unsupported" for fact in facts)
    scripts = detail.get("scripts") or []
    assert scripts
    reel = scripts[-1]["reel_doc"]
    ReelDoc.model_validate(reel)
    renders = detail.get("renders") or []
    assert renders
    render = renders[-1]
    mp4_path = render.get("mp4_path")
    assert mp4_path
    file_resp = api.get(f"/api/files/{mp4_path}")
    assert file_resp.status_code == 200
    assert file_resp.content[:8]  # non-empty
    qa = render.get("qa") or {}
    assert qa.get("passed") is True
    posts = detail.get("posts") or []
    assert len(posts) == 2


def test_manual_gates_edit_and_rerender(api: httpx.Client) -> None:
    created = api.post(
        "/api/runs",
        json={
            "topic": "How does a hash map work",
            "audience": "beginner",
            "angle": "interview prep",
            "target_seconds": 45,
            "auto_approve": False,
        },
    )
    created.raise_for_status()
    run_id = created.json()["run_id"]
    detail = _wait_status(api, run_id, {"awaiting_script_approval", "failed"})
    assert detail["status"] == "awaiting_script_approval", detail.get("error")
    script = (detail.get("scripts") or [])[-1]
    reel = script["reel_doc"]
    scenes = list(reel["scenes"])
    scenes[1]["narration"] = scenes[1]["narration"] + " Keep the explanation concrete."
    reel["scenes"] = scenes
    saved = api.put(f"/api/scripts/{script['id']}", json=reel)
    saved.raise_for_status()
    api.post(f"/api/runs/{run_id}/resume", json={"action": "approve"}).raise_for_status()
    detail = _wait_status(api, run_id, {"awaiting_publish_approval", "failed"})
    assert detail["status"] == "awaiting_publish_approval", detail.get("error")
    render = (detail.get("renders") or [])[-1]
    rerender = api.post(f"/api/scripts/{script['id']}/render")
    rerender.raise_for_status()
    new_render_id = rerender.json()["render_id"]
    deadline = time.time() + TIMEOUT_S
    latest = render
    while time.time() < deadline:
        got = api.get(f"/api/renders/{new_render_id}")
        got.raise_for_status()
        latest = got.json()
        if latest.get("status") in {"done", "error"}:
            break
        time.sleep(3)
    assert latest.get("status") == "done"
    api.post(f"/api/runs/{run_id}/resume", json={"action": "approve"}).raise_for_status()
    detail = _wait_status(api, run_id, {"done", "failed"})
    assert detail["status"] == "done", detail.get("error")
    posts = detail.get("posts") or []
    assert len(posts) >= 2
