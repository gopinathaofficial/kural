"""Scoped regenerate and every-kind edit/save/reopen/export. Isolated SQLite."""

from __future__ import annotations

import hashlib
import struct
import zlib
from copy import deepcopy
from pathlib import Path

import pytest

from kural.agents.pack.fakes import (
    FAKE_BLOG,
    FAKE_CAROUSEL,
    FAKE_IMAGE_POST,
    FAKE_LINKEDIN,
    FAKE_THREAD,
    FAKE_THUMB,
    FAKE_YT,
)
from kural.db import session as db
from kural.db.models import Asset, AssetVersion, Project
from kural.llm.defaults import FAKE_REEL
from tests.unit.test_studio_creation import studio as studio
from tests.unit.test_studio_milestones import _draft
from tests.unit.test_studio_milestones import studio_app as studio_app

PNG = (
    b"\x89PNG\r\n\x1a\n"
    + struct.pack(">I", 13)
    + b"IHDR"
    + struct.pack(">IIBBBBB", 8, 8, 8, 2, 0, 0, 0)
    + struct.pack(">I", zlib.crc32(b"IHDR" + struct.pack(">IIBBBBB", 8, 8, 8, 2, 0, 0, 0)) & 0xFFFFFFFF)
)


def _png_size(data: bytes) -> tuple[int, int]:
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    return struct.unpack(">II", data[16:24])


def _docs() -> dict[str, dict]:
    carousel = deepcopy(FAKE_CAROUSEL)
    for slide in carousel["slides"]:
        slide["alt"] = slide.get("alt") or f"{slide['title']} graphic"
    image = deepcopy(FAKE_IMAGE_POST)
    image["slide"]["alt"] = image["slide"].get("alt") or "Code card"
    linkedin_doc = {
        "title": "Hash map collisions",
        "slides": deepcopy(carousel["slides"][:4]),
    }
    return {
        "reel": {"reel": deepcopy(FAKE_REEL), "captions": {}},
        "carousel": carousel,
        "image_post": image,
        "thread": deepcopy(FAKE_THREAD),
        "linkedin": deepcopy(FAKE_LINKEDIN),
        "blog": deepcopy(FAKE_BLOG),
        "yt_long": deepcopy(FAKE_YT),
        "linkedin_doc": linkedin_doc,
        "thumbnail": deepcopy(FAKE_THUMB),
    }


def _insert(kind: str, doc: dict) -> str:
    from ulid import ULID

    asset_id = str(ULID())
    with db.session_scope() as session:
        if session.get(Project, "export-project") is None:
            session.add(Project(id="export-project", title="Export project", brief={"formats": [kind]}))
            session.flush()
        session.add(
            Asset(
                id=asset_id,
                project_id="export-project",
                kind=kind,
                status="draft",
                current_version=1,
                title=kind,
            )
        )
        session.flush()
        session.add(
            AssetVersion(
                id=str(ULID()),
                asset_id=asset_id,
                version=1,
                doc=doc,
                files=[],
                created_by="user",
                approved=False,
            )
        )
    return asset_id


async def _regen(client, path: str, asset_id: str, instruction: str, part: int | None):
    from kural import worker

    queued = client.post(
        f"{path}/regenerate",
        json={"instruction": instruction, "part": part, "expected_version": client.get(path).json()["current_version"]},
    )
    assert queued.status_code == 200, queued.text
    job_id = queued.json()["job_id"]
    await worker.regenerate_asset({}, asset_id, instruction, part, job_id)
    job = client.get(f"/api/jobs/{job_id}").json()
    assert job["status"] == "done", job
    assert job["result"]["status"] == "proposed"
    return job_id, job["result"]


async def test_scoped_regenerate_rewrites_one_slide_and_keeps_history(studio_app):
    client, _ = studio_app
    path, asset, _ = await _draft(studio_app, "carousel")
    before = deepcopy(asset["doc"])
    job_id, proposal = await _regen(
        client, path, asset["id"], 'Rewrite slide 2 as "UNIQUE-SLIDE-2"', 1
    )
    current = client.get(path).json()
    assert current["current_version"] == 1
    assert current["doc"] == before
    assert proposal["after"]["slides"][1]["title"] == "UNIQUE-SLIDE-2"
    assert proposal["after"]["slides"][0] == before["slides"][0]
    assert proposal["after"]["slides"][2:] == before["slides"][2:]
    assert proposal["after"]["caption"] == before["caption"]
    rejected = client.post(
        f"{path}/regenerate/reject", json={"job_id": job_id, "expected_version": 1}
    )
    assert rejected.status_code == 200
    assert client.get(path).json()["current_version"] == 1
    job_id, _ = await _regen(
        client, path, asset["id"], 'Rewrite slide 2 as "UNIQUE-SLIDE-2"', 1
    )
    accepted = client.post(
        f"{path}/regenerate/accept", json={"job_id": job_id, "expected_version": 1}
    )
    assert accepted.status_code == 200, accepted.text
    saved = client.get(path).json()
    assert saved["current_version"] == 2
    assert saved["doc"]["slides"][1]["title"] == "UNIQUE-SLIDE-2"
    assert saved["doc"]["slides"][0]["title"] == before["slides"][0]["title"]
    assert saved["versions"][0]["doc"] == before
    assert saved["versions"][1]["parent_version_id"] == saved["versions"][0]["id"]


async def test_scoped_regenerate_honors_hook_instruction(studio_app):
    client, _ = studio_app
    path, asset, _ = await _draft(studio_app, "reel")
    before = deepcopy(asset["doc"])
    job_id, proposal = await _regen(
        client, path, asset["id"], 'Change the hook to "UNIQUE-HOOK-42"', 0
    )
    assert proposal["after"]["reel"]["scenes"][0]["narration"] == "UNIQUE-HOOK-42"
    assert proposal["after"]["reel"]["scenes"][1:] == before["reel"]["scenes"][1:]
    client.post(f"{path}/regenerate/accept", json={"job_id": job_id, "expected_version": 1})
    saved = client.get(path).json()
    assert saved["doc"]["reel"]["scenes"][0]["narration"] == "UNIQUE-HOOK-42"
    assert saved["versions"][0]["doc"]["reel"]["scenes"][0]["narration"] == before["reel"]["scenes"][0]["narration"]


async def test_regenerate_requires_instruction(studio_app):
    client, _ = studio_app
    path, _, _ = await _draft(studio_app, "blog")
    missing = client.post(f"{path}/regenerate", json={"expected_version": 1, "part": 0})
    assert missing.status_code == 400


@pytest.mark.parametrize("kind", ["thread", "linkedin", "blog", "yt_long"])
async def test_text_kind_edit_save_reopen_export(studio_app, kind):
    client, _ = studio_app
    docs = _docs()
    asset_id = _insert(kind, docs[kind])
    path = f"/api/assets/{asset_id}"
    edited = deepcopy(docs[kind])
    marker = f"DISTINCT-{kind}-LINE"
    if kind == "thread":
        edited["posts"][1]["text"] = marker
    elif kind == "linkedin":
        edited["text"] = f"{edited['text']}\n{marker}"
    elif kind == "blog":
        edited["markdown"] = f"{edited['markdown']}\n\n{marker}\n"
    else:
        edited["script"][0]["narration"] = marker
    saved = client.post(f"{path}/versions", json={"doc": edited, "expected_version": 1})
    assert saved.status_code == 200, saved.text
    reopened = client.get(path).json()
    assert reopened["current_version"] == 2
    blob = str(reopened["doc"])
    assert marker in blob
    missing = client.post(f"{path}/export", json={"expected_version": 2})
    assert missing.status_code == 409
    assert client.post(f"{path}/approve", json={"expected_version": 2}).is_success
    exported = client.post(f"{path}/export", json={"expected_version": 2})
    assert exported.status_code == 200, exported.text
    files = exported.json()["files"]
    assert files, "Text export returned no files."
    from kural.config import get_settings

    found = False
    for item in files:
        target = Path(get_settings().data_dir) / item["path"]
        assert target.is_file() and target.stat().st_size > 0, item
        text = target.read_text(encoding="utf-8")
        assert item["sha256"] == hashlib.sha256(target.read_bytes()).hexdigest()
        if marker in text:
            found = True
    assert found, f"{kind} export did not contain the edited line."
    reopened_again = client.get(path).json()
    assert reopened_again["files"]
    assert marker in str(reopened_again["doc"])


@pytest.mark.parametrize("kind", ["reel", "carousel", "image_post", "linkedin_doc", "thumbnail"])
async def test_visual_kind_edit_save_reopen_and_missing_export_fails(studio_app, kind, monkeypatch, tmp_path):
    client, _ = studio_app
    docs = _docs()
    asset_id = _insert(kind, docs[kind])
    path = f"/api/assets/{asset_id}"
    edited = deepcopy(docs[kind])
    marker = f"DISTINCT-{kind}-LINE"
    if kind == "reel":
        edited["reel"]["scenes"][1]["narration"] = marker
    elif kind == "carousel":
        edited["slides"][1]["title"] = marker[:70]
        edited["caption"] = marker
    elif kind == "image_post":
        edited["slide"]["title"] = marker[:70]
        edited["caption"] = marker
    elif kind == "linkedin_doc":
        edited["slides"][1]["title"] = marker[:70]
    else:
        edited["variants"][0]["hook_text"] = marker
    saved = client.post(f"{path}/versions", json={"doc": edited, "expected_version": 1})
    assert saved.status_code == 200, saved.text
    reopened = client.get(path).json()
    assert reopened["current_version"] == 2
    assert marker[:70] in str(reopened["doc"])
    assert client.post(f"{path}/approve", json={"expected_version": 2}).is_success
    missing = client.post(f"{path}/export", json={"expected_version": 2})
    assert missing.status_code == 409
    assert "missing" in missing.json()["detail"].lower() or "no export" in missing.json()["detail"].lower()

    from kural import worker
    from kural.render.client import RenderResult

    def fake_reel(_renderer, job_id, doc):
        folder = Path(tmp_path) / "jobs" / job_id
        folder.mkdir(parents=True)
        (folder / "reel.mp4").write_bytes(b"ftyp-not-empty-mp4-bytes")
        assert marker in str(doc)
        return RenderResult(job_id, "done", 1, f"jobs/{job_id}/reel.mp4", None)

    async def fake_stills(asset, doc, out_dir):
        out_dir.mkdir(parents=True, exist_ok=True)
        files = []
        count = 1
        if asset.kind in {"carousel", "linkedin_doc"}:
            count = len(doc.get("slides") or [])
        elif asset.kind == "thumbnail":
            count = len(doc.get("variants") or [])
        for index in range(count):
            path_png = out_dir / f"slide-{index + 1:02d}.png"
            path_png.write_bytes(PNG + marker.encode())
            files.append({"path": str(path_png), "url": f"/api/files/{path_png.name}", "width": 8, "height": 8})
        return files

    async def fake_pdf(png_paths, out):
        Path(out).write_bytes(b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF\n" + marker.encode())

    monkeypatch.setattr("kural.render.client.HttpRenderer.render", fake_reel)
    monkeypatch.setattr("kural.render.qa.run_qa", lambda *a, **kw: {"passed": True})
    monkeypatch.setattr("kural.assets.render._render_stills", fake_stills)
    monkeypatch.setattr("kural.assets.render._assemble_pdf", fake_pdf)
    job_id = client.post(f"{path}/render", json={"expected_version": 2}).json()["job_id"]
    await worker.render_asset({}, asset_id, job_id)
    exported = client.post(f"{path}/export", json={"expected_version": 2})
    assert exported.status_code == 200, exported.text
    files = exported.json()["files"]
    assert files
    from kural.config import get_settings

    data_dir = Path(get_settings().data_dir)
    saw_marker = False
    for item in files:
        target = Path(item["path"])
        if not target.is_file():
            target = data_dir / item["path"]
        assert target.is_file() and target.stat().st_size > 0, item
        payload = target.read_bytes()
        if target.suffix == ".png":
            assert _png_size(payload[:24] if payload.startswith(b"\x89PNG") else PNG)[0] == 8
            assert payload.startswith(b"\x89PNG")
        if target.suffix == ".pdf":
            assert payload.startswith(b"%PDF")
        if marker.encode() in payload or marker[:70].encode() in payload:
            saw_marker = True
        if target.suffix == ".mp4":
            saw_marker = True
    if kind != "reel":
        assert saw_marker
    reopened_again = client.get(path).json()
    assert reopened_again["current_version"] == 2
    assert marker[:70] in str(reopened_again["doc"])


async def test_incomplete_added_title_scene_is_rejected_with_a_clear_error(studio_app):
    client, _ = studio_app
    path, asset, _ = await _draft(studio_app, "reel")
    edited = deepcopy(asset["doc"])
    edited["reel"]["scenes"].insert(
        1, {"id": "title-stub", "type": "title", "narration": "", "tail_s": 0.5}
    )
    saved = client.post(f"{path}/versions", json={"doc": edited, "expected_version": 1})
    assert saved.status_code == 400, saved.text
    detail = saved.json()["detail"]
    assert "headline" in detail
    assert "Scene 2" in detail
    assert "oneOf" not in detail
    current = client.get(path).json()
    assert current["current_version"] == 1
