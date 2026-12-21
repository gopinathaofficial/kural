# ruff: noqa: E501
from kural.agents.visuals import run_visuals
from kural.agents.visuals.heuristics import enforce_budget, first_anchor
from kural.agents.visuals.schemas import VisualBudget
from kural.llm.fake import FakeLLM
from kural.reel.schema import ReelDoc, SceneVisual

META = {
    "slug": "gd", "brand": "Kural", "handle": "@kural", "category": "TECH",
    "title": "Gradient descent", "hashtags": ["#a"], "voice": "af_heart", "speed": 1.1,
}


def _reel() -> dict:
    return {
        "meta": META,
        "scenes": [
            {"id": "s1", "type": "title", "narration": "Training a model is a walk downhill.",
             "headline": "Downhill", "sub": "x", "eyebrow": "TECH", "chips": []},
            {"id": "s2", "type": "title",
             "narration": "In 1847 Cauchy invented the method.",
             "headline": "Cauchy", "sub": "x", "eyebrow": "TECH", "chips": []},
            *[
                {"id": f"s{i}", "type": "title", "narration": f"Point number {i} matters.",
                 "headline": "H", "sub": "x", "eyebrow": "TECH", "chips": []}
                for i in range(3, 5)
            ],
            {"id": "end", "type": "cta", "narration": "Follow for more.",
             "line1": "a", "line2": "b"},
        ],
    }


def _no_llm() -> FakeLLM:
    return FakeLLM({"default": "not json"})


def test_rules_fallback_builds_valid_grounded_shots() -> None:
    out = run_visuals(_reel(), chat=_no_llm())
    assert out["visuals_valid"], out["validate_errors"]
    doc = ReelDoc.model_validate(out["reel"])
    first, second = doc.scenes[0].visual, doc.scenes[1].visual
    assert first and first.world and first.world.kit == "terrain"
    assert second and second.backdrop and second.backdrop.kind == "archive"
    assert second.backdrop.query == "Cauchy"
    assert any(c.do == "eraTicker" and c.value == "1847" for c in second.cues)
    assert doc.scenes[-1].visual and doc.scenes[-1].visual.transitionOut is None
    assert out["preview"]["frames"]


def test_llm_cannot_invent_asset_paths_or_unspoken_anchors() -> None:
    plan = {"shots": [
        {"scene_id": "s1", "visual": {
            "backdrop": {"kind": "archive", "query": "X", "src": "/etc/passwd", "treatment": "parallax"},
            "camera": [{"move": "pushIn", "at": "word:nonexistent"}]}},
        {"scene_id": "s2", "visual": {"camera": [{"move": "pan", "at": 0.5}]}},
    ]}
    out = run_visuals(_reel(), chat=FakeLLM({"shot_planner": plan, "default": "not json"}))
    for scene in out["reel"]["scenes"]:
        backdrop = (scene.get("visual") or {}).get("backdrop") or {}
        assert not backdrop.get("src")
    assert out["visuals_valid"] or out["validate_attempts"] == 3


def test_metaphor_scenes_are_left_alone() -> None:
    reel = _reel()
    reel["scenes"][1] = {"id": "s2", "type": "metaphor", "narration": "A ball rolls downhill.",
                         "elements": [{"id": "ball"}]}
    out = run_visuals(reel, chat=_no_llm())
    assert out["visuals_valid"], out["validate_errors"]
    assert "visual" not in out["reel"]["scenes"][1]
    assert out["reel"]["scenes"][0]["visual"]


def test_budget_downgrades_extra_clips() -> None:
    visuals = {
        f"s{i}": SceneVisual.model_validate(
            {"backdrop": {"kind": "clip", "engine": "wan", "prompt": "p"}, "camera": [{"move": "pan"}]}
        )
        for i in range(5)
    }
    notes = enforce_budget(visuals, VisualBudget(max_clips=2, max_gpu_minutes=100))
    assert sum(1 for v in visuals.values() if v.backdrop.kind == "clip") == 2
    assert len(notes) == 3


def test_first_anchor_requires_spoken_word() -> None:
    assert first_anchor("Cauchy invented it", ["Augustin Cauchy"]) == "word:cauchy"
    assert first_anchor("nothing here", ["Cauchy"]) is None


def test_info_dense_scenes_keep_their_card_and_cta_never_hero() -> None:
    reel = _reel()
    reel["scenes"][2] = {
        "id": "s3", "type": "code", "narration": "Point number 3 matters.",
        "lines": ["x = 1"],
    }
    out = run_visuals(reel, chat=_no_llm())
    assert out["visuals_valid"], out["validate_errors"]
    scenes = {s["id"]: s for s in out["reel"]["scenes"]}
    assert scenes["s3"]["visual"]["overlay"] == "pattern"
    assert scenes["end"]["visual"]["overlay"] == "pattern"
    assert scenes["s1"]["visual"]["overlay"] == "hero"


def test_motifs_use_only_bundled_icons_and_photos_are_not_used():
    from kural.reel.schema import ReelDoc

    reel = _reel()
    out = run_visuals(reel, chat=FakeLLM({"default": "not json"}))
    icons = {m["icon"] for s in out["reel"]["scenes"] for m in (s.get("visual") or {}).get("motifs", []) if m.get("kind", "icon") == "icon"}
    from kural.visuals.assets.lottie import icon_ids

    assert icons <= set(icon_ids())
    for s in out["reel"]["scenes"]:
        b = (s.get("visual") or {}).get("backdrop") or {}
        assert b.get("source") != "photo"
    ReelDoc.model_validate(out["reel"])


def test_narration_picks_meaningful_graphics():
    from kural.agents.visuals.heuristics import pick_graphics

    count = pick_graphics("GPT-3 has 175 billion knobs, and every step nudges all of them at once.")
    assert count[0]["kind"] == "counter" and count[0]["value"] == "175B"
    both = pick_graphics("Too big, and you leap over the valley. Too small, and you never arrive.")
    assert [m["value"] for m in both] == ["1.3", "0.08"]
    assert pick_graphics("Set the knobs right")[0]["kind"] == "sliders"
    assert pick_graphics("In 1847 he wrote this down") == []
