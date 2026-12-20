"""Brand kit unit tests with in-memory fakes. No compose Postgres required."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

import pytest
from fastapi.testclient import TestClient

from kural.agents.pipeline import PipelineDeps, _render
from kural.brand.inject import inject_brand
from kural.brand.repo import kit_to_out, update
from kural.brand.schema import BrandKitIn, BrandKitOut
from kural.db.models import BrandKit, RenderRow, ScriptRow
from kural.main import create_app
from kural.render.client import RenderResult


def _kit_row(**overrides: object) -> BrandKit:
    data: dict[str, object] = {
        "id": "01BRANDKITTEST000000000001",
        "name": "Gopinath",
        "handle": "@gopinath",
        "mark": "G/",
        "colors": {
            "primary": "#2E5BFF",
            "accent2": "#10B981",
            "ink": "#111827",
            "bg": "#F6F7F9",
            "card": "#FFFFFF",
        },
        "fonts": {"sans": "Inter", "display": "Space Grotesk", "mono": "JetBrains Mono"},
        "logo_path": None,
        "caption_style": "karaoke",
        "watermark": {"enabled": True, "position": "br", "opacity": 0.35},
        "intro": {"enabled": False, "duration_s": 0.8, "sting_path": None},
        "outro": {"enabled": False, "duration_s": 1.2, "sting_path": None},
        "pillars": [{"key": "dsa", "label": "DSA", "accent": "#F59E0B", "icon": "code"}],
        "version": 1,
        "active": True,
    }
    data.update(overrides)
    return BrandKit(**data)  # type: ignore[arg-type]


class FakeSession:
    def __init__(self, kit: BrandKit) -> None:
        self.kit = kit
        self.scripts: dict[str, ScriptRow] = {}
        self.renders: dict[str, RenderRow] = {}

    def get(self, model: type[object], key: str) -> object | None:
        if model is BrandKit and key == self.kit.id:
            return self.kit
        if model is ScriptRow:
            return self.scripts.get(key)
        if model is RenderRow:
            return self.renders.get(key)
        return None

    def add(self, row: object) -> None:
        if isinstance(row, RenderRow):
            self.renders[row.id] = row
        if isinstance(row, ScriptRow):
            self.scripts[row.id] = row
        if isinstance(row, BrandKit):
            self.kit = row

    def flush(self) -> None:
        return None

    def commit(self) -> None:
        return None

    def scalars(self, stmt: object) -> Any:
        entity = None
        descriptions = getattr(stmt, "column_descriptions", None)
        if descriptions:
            entity = descriptions[0].get("entity")

        class _Result:
            def __init__(self, row: BrandKit | None) -> None:
                self.row = row

            def first(self) -> BrandKit | None:
                return self.row

            def all(self) -> list[BrandKit]:
                return [self.row] if self.row is not None else []

        if entity is BrandKit:
            return _Result(self.kit)
        return _Result(None)


def test_update_bumps_version() -> None:
    kit = _kit_row()
    session = FakeSession(kit)
    updated = update(session, kit.id, BrandKitIn(handle="@gopinath.ai"))  # type: ignore[arg-type]
    assert updated.version == 2
    assert updated.handle == "@gopinath.ai"


def test_patch_bumps_version(monkeypatch: pytest.MonkeyPatch) -> None:
    kit = _kit_row()
    session = FakeSession(kit)

    @contextmanager
    def fake_scope() -> Iterator[FakeSession]:
        yield session

    monkeypatch.setattr("kural.brand.routes.session_scope", fake_scope)
    monkeypatch.setattr("kural.brand.routes.get_active", lambda _session: kit)
    with TestClient(create_app()) as client:
        before = client.get("/api/brand")
        assert before.status_code == 200
        assert before.json()["version"] == 1
        assert before.json()["captionStyle"] == "karaoke"
        patched = client.patch("/api/brand", json={"handle": "@gopinath.ai"})
        assert patched.status_code == 200
        body = patched.json()
        assert body["handle"] == "@gopinath.ai"
        assert body["version"] == 2


def _multipart(filename: str, content: bytes, content_type: str) -> tuple[bytes, str]:
    boundary = "----kuralbrand"
    body = (
        (
            f"--{boundary}\r\n"
            f'Content-Disposition: form-data; name="file"; filename="{filename}"\r\n'
            f"Content-Type: {content_type}\r\n\r\n"
        ).encode()
        + content
        + f"\r\n--{boundary}--\r\n".encode()
    )
    return body, f"multipart/form-data; boundary={boundary}"


def test_logo_rejects_oversize_and_wrong_type(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Any
) -> None:
    kit = _kit_row()
    session = FakeSession(kit)

    @contextmanager
    def fake_scope() -> Iterator[FakeSession]:
        yield session

    monkeypatch.setattr("kural.brand.routes.session_scope", fake_scope)
    monkeypatch.setattr("kural.brand.routes.get_active", lambda _session: kit)
    fake_settings = type("S", (), {"data_dir": tmp_path})()
    monkeypatch.setattr("kural.brand.routes.get_settings", lambda: fake_settings)

    with TestClient(create_app()) as client:
        huge, huge_type = _multipart("logo.png", b"\x89PNG" + b"x" * (2 * 1024 * 1024), "image/png")
        over = client.post("/api/brand/logo", content=huge, headers={"Content-Type": huge_type})
        assert over.status_code == 400

        bad, bad_type = _multipart("logo.gif", b"GIF89a", "image/gif")
        wrong = client.post("/api/brand/logo", content=bad, headers={"Content-Type": bad_type})
        assert wrong.status_code == 400


class FakeRenderer:
    def __init__(self) -> None:
        self.doc: dict[str, Any] | None = None

    def render(self, job_id: str, doc: dict[str, Any]) -> RenderResult:
        self.doc = doc
        return RenderResult(
            job_id=job_id,
            status="done",
            progress=1.0,
            mp4_path=f"jobs/{job_id}/reel.mp4",
            thumb_path=f"jobs/{job_id}/thumb.png",
        )


def _reel() -> dict[str, Any]:
    return {
        "meta": {
            "slug": "hash-map-collisions",
            "brand": "G/",
            "handle": "@gopinath",
            "category": "TECH",
            "title": "Hash map collisions",
            "hashtags": ["#shorts"],
        },
        "scenes": [
            {
                "id": "title",
                "type": "title",
                "narration": "A hash map looks simple until two keys collide.",
                "headline": "When keys collide",
            },
            {
                "id": "compare",
                "type": "comparison",
                "narration": "Chaining keeps a list. Probing walks forward.",
                "left": {"title": "Chaining", "rows": [{"icon": "layers", "label": "list"}]},
                "right": {"title": "Probing", "rows": [{"icon": "arrow", "label": "walk"}]},
            },
            {
                "id": "point",
                "type": "keypoint",
                "narration": "Collisions are normal.",
                "term": "Collision",
                "definition": "Two keys share a bucket.",
            },
            {
                "id": "note",
                "type": "keypoint",
                "narration": "Load factor tells you when to grow.",
                "term": "Load factor",
                "definition": "Entries divided by buckets.",
            },
            {
                "id": "cta",
                "type": "cta",
                "narration": "Follow for more simple explanations.",
                "line1": "Follow",
                "line2": "for more",
            },
        ],
    }


def test_render_injects_brand(monkeypatch: pytest.MonkeyPatch) -> None:
    kit = _kit_row(handle="@gopinath.ai", version=4)
    session = FakeSession(kit)
    reel = _reel()
    script = ScriptRow(id="script1", run_id="run1", version=1, reel_doc=reel, approved=True,
                       reviewed_version=1)
    session.scripts[script.id] = script
    session.renders["render1"] = RenderRow(
        id="render1", script_id=script.id, reviewed_version=1, status="running"
    )
    renderer = FakeRenderer()

    monkeypatch.setattr("kural.agents.pipeline._mark", lambda *_args, **_kwargs: None)
    monkeypatch.setattr("kural.agents.pipeline.publish_event", lambda *_args, **_kwargs: None)
    monkeypatch.setattr("kural.brand.inject.get_active", lambda _session: kit)

    deps = PipelineDeps(
        settings=None,  # type: ignore[arg-type]
        session=session,  # type: ignore[arg-type]
        checkpointer=None,
        chat=None,
        reasoner=None,
        renderer=renderer,
    )
    _render({"run_id": "run1", "script_id": "script1", "render_id": "render1"}, deps)
    assert renderer.doc is not None
    meta = renderer.doc["meta"]
    assert isinstance(meta["brand"], dict)
    assert meta["brand"]["handle"] == "@gopinath.ai"
    assert meta["brandVersion"] == 4
    assert meta["handle"] == "@gopinath.ai"


def test_inject_brand_helper() -> None:
    kit = BrandKitOut(
        id="1",
        name="Gopinath",
        handle="@gopinath.ai",
        mark="G/",
        colors={"primary": "#2E5BFF"},
        fonts={"sans": "Inter"},
        logo_path=None,
        caption_style="karaoke",
        watermark={},
        intro={},
        outro={},
        pillars=[],
        version=3,
        active=True,
    )
    injected = inject_brand(_reel(), kit)
    assert injected["meta"]["brand"]["handle"] == "@gopinath.ai"
    assert injected["meta"]["brandVersion"] == 3


def test_kit_to_out_aliases() -> None:
    payload = kit_to_out(_kit_row()).model_dump(by_alias=True)
    assert "logoPath" in payload
    assert "captionStyle" in payload
    assert payload["captionStyle"] == "karaoke"
