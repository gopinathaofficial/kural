import asyncio

from kural.gpu.client import GpuClient
from kural.visuals import prepare as prep_mod
from kural.visuals.prepare import prepare_visuals


def _reel():
    def scene(i, backdrop):
        return {"id": f"s{i}", "type": "title", "narration": "x", "visual": {"backdrop": backdrop}}
    return {"scenes": [
        scene(1, {"kind": "still", "prompt": "a hill", "seed": 3, "treatment": "parallax"}),
        scene(2, {"kind": "archive", "query": "Nobody Known", "treatment": "cutout"}),
        scene(3, {"kind": "clip", "prompt": "rolling ball", "engine": "ltx"}),
    ]}


def test_prepare_fills_paths_degrades_and_caches(monkeypatch, tmp_path):
    monkeypatch.setenv("KURAL_FAKE_GPU", "1")
    from kural.config import get_settings
    get_settings.cache_clear()

    async def no_portrait(query, cache, http=None):
        return None

    monkeypatch.setattr(prep_mod, "fetch_portrait", no_portrait)
    gpu = GpuClient()
    out, report = asyncio.run(prepare_visuals(_reel(), data_dir=tmp_path, gpu=gpu))
    s1, s2, s3 = (s["visual"]["backdrop"] for s in out["scenes"])
    assert s1["src"].startswith("assets/") and s1["depth"].startswith("assets/")
    assert s2["kind"] == "gradient" and "src" not in s2
    assert s3["src"].endswith(".mp4")
    assert any("no openly licensed" in n for n in report.notes)
    calls = len(report.gpu_calls)
    out2, report2 = asyncio.run(prepare_visuals(_reel(), data_dir=tmp_path, gpu=gpu))
    assert out2 == out and len(report2.gpu_calls) < calls
    get_settings.cache_clear()


def test_manim_backdrop_becomes_a_cached_clip_or_degrades(tmp_path, monkeypatch):
    import asyncio

    from kural.gpu.client import GpuClient
    from kural.visuals import manim as manim_clips
    from kural.visuals.prepare import prepare_visuals

    reel = {"scenes": [{"id": "a", "duration": 4.0, "visual": {"backdrop": {"kind": "manim", "template": "descent", "params": {"lr": 0.3}}}}]}

    async def fake_render(name, params, out, seconds):
        out.write_bytes(b"mp4")
        return True

    monkeypatch.setattr(manim_clips, "available", lambda: True)
    monkeypatch.setattr(manim_clips, "render_clip", fake_render)
    prepared, prep = asyncio.run(prepare_visuals(reel, data_dir=tmp_path, gpu=GpuClient()))
    b = prepared["scenes"][0]["visual"]["backdrop"]
    assert b["kind"] == "clip" and b["src"].startswith("assets/") and prep.keys

    monkeypatch.setattr(manim_clips, "available", lambda: False)
    prepared, prep = asyncio.run(prepare_visuals(reel | {"scenes": [{**reel["scenes"][0], "id": "b", "duration": 9.0}]}, data_dir=tmp_path, gpu=GpuClient()))
    assert prepared["scenes"][0]["visual"]["backdrop"]["kind"] == "gradient"
    assert any("manim" in n for n in prep.notes)
