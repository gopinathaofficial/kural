# ruff: noqa: E501
"""Isolated pipeline: director -> approved shots -> assets (fake GPU, no network) -> QA. Touches only tmp."""

import asyncio
import json
from pathlib import Path

import pytest

from kural.agents.visuals import run_visuals
from kural.gpu.client import GpuClient
from kural.llm.fake import FakeLLM
from kural.reel.schema import ReelDoc
from kural.visuals import prepare as prep_mod
from kural.visuals.prepare import prepare_visuals
from kural.visuals.qa import license_report
from tests.unit.visuals.test_director import _reel

SCHEMA = Path(__file__).resolve().parents[5] / "apps" / "renderer" / "schema" / "reel.schema.json"


def test_director_to_assets_to_license_qa(monkeypatch, tmp_path):
    monkeypatch.setenv("KURAL_FAKE_GPU", "1")
    from kural.config import get_settings
    get_settings.cache_clear()
    out = run_visuals(_reel(), chat=FakeLLM({"default": "not json"}))
    assert out["visuals_valid"]

    async def portrait(query, cache, http=None, **kw):
        path = cache.path_for("portrait", "jpg")
        path.write_bytes(b"jpg")
        cache.put("portrait", file=path.name, license="Public domain", credit=None)
        return {"key": "portrait", **cache.get("portrait")}

    monkeypatch.setattr(prep_mod, "fetch_portrait", portrait)
    prepared, report = asyncio.run(prepare_visuals(out["reel"], data_dir=tmp_path, gpu=GpuClient()))
    ReelDoc.model_validate(prepared)
    archive = next(s for s in prepared["scenes"] if (s.get("visual") or {}).get("backdrop", {}).get("kind") == "archive")
    assert archive["visual"]["backdrop"]["src"].startswith("assets/")
    assert license_report(prepared, tmp_path)["passed"]
    assert report.keys
    get_settings.cache_clear()


def test_director_output_matches_renderer_schema():
    jsonschema = pytest.importorskip("jsonschema")
    out = run_visuals(_reel(), chat=FakeLLM({"default": "not json"}))
    jsonschema.validate(json.loads(json.dumps(out["reel"])), json.loads(SCHEMA.read_text()))


def test_long_scenes_get_a_second_shot_that_resolves_and_validates():
    reel = _reel()
    for sc in reel["scenes"]:
        sc["narration"] = sc["narration"] + " and then, after a long careful pause, everything about the situation changed completely forever"
    out = run_visuals(reel, chat=FakeLLM({"default": "not json"}))
    with_shots = [s for s in out["reel"]["scenes"] if (s.get("visual") or {}).get("shots")]
    assert with_shots, "expected at least one scene to be split into shots"
    for scene in with_shots:
        shot = scene["visual"]["shots"][0]
        assert shot["at"].startswith("word:")
        assert scene["type"] not in {"code", "table", "cta"}
    ReelDoc.model_validate(out["reel"])
