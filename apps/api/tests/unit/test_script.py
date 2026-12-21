import json
import re
from pathlib import Path

from kural.agents.script.graph import run_script
from kural.agents.script.nodes import make_validate
from kural.llm.fake import FakeLLM
from kural.reel.schema import (
    ICON_NAMES,
    ReelDoc,
    narration_word_count,
    require_valid_reel,
    within_word_budget,
)

REPO = Path(__file__).resolve().parents[4]
PATTERNS_TS = REPO / "packages" / "templates" / "src" / "patterns" / "index.ts"
ICONS_TS = REPO / "packages" / "templates" / "src" / "icons.tsx"

# 45s * 2.6 = 117 words, allowed band 105.3 to 128.7.
FAKE_REEL = {
    "meta": {
        "slug": "hash-map-collisions",
        "brand": "Kural",
        "handle": "@kural",
        "category": "TECH",
        "title": "Hash map collisions",
        "hashtags": ["#shorts", "#tech"],
        "voice": "af_heart",
        "speed": 1.1,
    },
    "scenes": [
        {
            "id": "title",
            "type": "title",
            "narration": (
                "A hash map looks simple until two different keys land in the same bucket. "
                "That clash is called a collision."
            ),
            "headline": "When keys collide",
            "sub": "hash maps",
            "eyebrow": "TECH EXPLAINED",
            "chips": [{"icon": "database", "label": "buckets"}],
        },
        {
            "id": "compare",
            "type": "comparison",
            "narration": (
                "One fix is chaining. The bucket keeps a short list of entries. "
                "The other fix is probing. "
                "The map walks forward until it finds the key or an empty slot."
            ),
            "left": {
                "title": "Chaining",
                "sub": "list in the bucket",
                "accent": "blue",
                "rows": [{"icon": "layers", "label": "linked entries"}],
                "note": "walk the list",
            },
            "right": {
                "title": "Probing",
                "sub": "next open slot",
                "accent": "amber",
                "rows": [{"icon": "arrow", "label": "scan forward"}],
                "note": "open addressing",
            },
        },
        {
            "id": "points",
            "type": "bullets",
            "narration": (
                "A good hash spreads keys across buckets. When the load factor grows, "
                "chains get longer and each lookup does more work."
            ),
            "title": "What keeps lookups cheap",
            "items": [
                {"icon": "check", "label": "Spread", "text": "Keys land in different buckets."},
                {"icon": "alert", "label": "Load", "text": "Resize before chains grow."},
            ],
        },
        {
            "id": "code",
            "type": "code",
            "narration": (
                "When the table is too full, allocate a larger array and rehash every key. "
                "Old bucket positions are not reused blindly."
            ),
            "lang": "python",
            "file": "resize.py",
            "lines": ["if load > 0.75:", "    grow_and_rehash()"],
            "highlight": 1,
        },
        {
            "id": "takeaway",
            "type": "keypoint",
            "narration": (
                "Collisions are normal. The design goal is to keep every bucket short "
                "so the average lookup stays close to constant time."
            ),
            "term": "Keep buckets short",
            "definition": "spread keys, then resize",
            "accent": "blue",
        },
        {
            "id": "cta",
            "type": "cta",
            "narration": (
                "Follow for more simple explanations of the data structures behind everyday code."
            ),
            "line1": "Simple tech",
            "line2": "explained.",
            "follow": "Follow",
        },
    ],
}


def _fake() -> FakeLLM:
    return FakeLLM(
        {
            "hook_generator": {
                "hooks": [
                    {"style": "curiosity_gap", "text": "Why can two keys share one bucket?"},
                    {"style": "contrarian", "text": "Collisions are not a bug."},
                    {
                        "style": "interview_question",
                        "text": "How does a hash map handle collisions?",
                    },
                    {"style": "youre_doing_it_wrong", "text": "You are ignoring the load factor."},
                    {"style": "stat", "text": "Average lookup stays near constant time."},
                ]
            },
            "hook_scorer": {
                "scores": [
                    {"index": 0, "score": 7, "reason": "ok"},
                    {"index": 1, "score": 8, "reason": "ok"},
                    {"index": 2, "score": 9, "reason": "clearest"},
                    {"index": 3, "score": 6, "reason": "ok"},
                    {"index": 4, "score": 7, "reason": "ok"},
                ]
            },
            "script_writer": {
                "beats": [
                    {"role": "hook", "narration": FAKE_REEL["scenes"][0]["narration"]},
                    {"role": "problem", "narration": FAKE_REEL["scenes"][1]["narration"]},
                    {"role": "explanation", "narration": FAKE_REEL["scenes"][2]["narration"]},
                    {"role": "example", "narration": FAKE_REEL["scenes"][3]["narration"]},
                    {"role": "takeaway", "narration": FAKE_REEL["scenes"][4]["narration"]},
                    {"role": "cta", "narration": FAKE_REEL["scenes"][5]["narration"]},
                ]
            },
            "scene_director": FAKE_REEL,
            "critic": {
                "hook_strength": 9,
                "technical_accuracy": 9,
                "clarity": 8,
                "pacing": 8,
                "visual_variety": 8,
                "cta": 8,
                "notes": "Ship it.",
            },
            "caption_writer": {
                "youtube": {
                    "title": "How hash maps handle collisions #shorts",
                    "description": "Chaining and probing, with sources.",
                },
                "instagram": {
                    "caption": "Hash map collisions, explained simply.",
                    "hashtags": ["#tech", "#coding", "#shorts", "#python", "#computerscience"],
                },
            },
        }
    )


def test_fake_script_reel_validates() -> None:
    doc = ReelDoc.model_validate(FAKE_REEL)
    assert within_word_budget(doc, 45), narration_word_count(doc)

    state = run_script(
        {
            "summary": "Hash maps resolve collisions with chaining or probing.",
            "key_facts": [
                {
                    "claim": "Collisions are resolved by chaining or open addressing.",
                    "source_ids": ["src_docs"],
                    "support": "supported",
                }
            ],
            "misconceptions": ["A hash map never collides."],
            "analogies": [],
            "code_examples": [],
            "numbers_and_stats": [],
            "open_gaps": [],
        },
        brief={"topic": "hash map collisions", "audience": "intermediate", "target_seconds": 45},
        chat=_fake(),
        reasoner=_fake(),
    )
    reel = ReelDoc.model_validate(state["reel"])
    assert reel.scenes[0].type == "title"
    assert reel.scenes[-1].type == "cta"
    assert 5 <= len(reel.scenes) <= 10
    assert within_word_budget(reel, 45)
    assert state["captions"]["youtube"]["title"]
    assert "caption_writer" in state["visited"]


def test_unknown_icon_falls_back_to_box() -> None:
    payload = json.loads(json.dumps(FAKE_REEL))
    payload["scenes"][0]["chips"][0]["icon"] = "not-a-real-icon"
    doc = ReelDoc.model_validate(payload)
    title = doc.scenes[0]
    assert title.type == "title"
    assert title.chips[0].icon == "box"


def test_pattern_discriminators_match_renderer_registry() -> None:
    source = PATTERNS_TS.read_text(encoding="utf-8")
    block = re.search(r"export const PATTERNS[^=]*=\s*\{(.*?)\};", source, re.S)
    assert block is not None
    ts_keys = set(re.findall(r"^\s*([A-Za-z_][A-Za-z0-9_]*)\s*:", block.group(1), re.M))
    schema = ReelDoc.model_json_schema()
    mapping = schema["properties"]["scenes"]["items"]["discriminator"]["mapping"]
    assert set(mapping) == ts_keys

    icons = ICONS_TS.read_text(encoding="utf-8")
    icon_block = re.search(r"export const ICONS[^=]*=\s*\{(.*?)\n\};", icons, re.S)
    assert icon_block is not None
    icon_keys = set(re.findall(r"^\s*([A-Za-z_][A-Za-z0-9_]*)\s*:", icon_block.group(1), re.M))
    assert set(ICON_NAMES) == icon_keys


def test_new_pattern_scenes_validate() -> None:
    payload = json.loads(json.dumps(FAKE_REEL))
    payload["meta"]["theme"] = "dark"
    payload["meta"]["hook"] = "Keys collide"
    payload["scenes"][2] = {
        "id": "points",
        "type": "diagram",
        "narration": payload["scenes"][2]["narration"],
        "title": "Lookup path",
        "nodes": [
            {"id": "key", "label": "Key", "icon": "code"},
            {"id": "bucket", "label": "Bucket", "icon": "database"},
        ],
        "edges": [{"from": "key", "to": "bucket", "label": "hash"}],
    }
    payload["scenes"][3] = {
        "id": "code",
        "type": "table",
        "narration": payload["scenes"][3]["narration"],
        "title": "Lookup cost",
        "columns": ["Op", "Hash map", "Tree"],
        "rows": [["get", "O(1)", "O(log n)"]],
    }
    doc = ReelDoc.model_validate(payload)
    assert doc.meta.theme == "dark"
    assert doc.scenes[2].type == "diagram"
    assert doc.scenes[3].type == "table"


def _metaphor_reel(*, elements: list[dict] | None = None) -> dict:
    payload = json.loads(json.dumps(FAKE_REEL))
    payload["scenes"][2] = {
        "id": "points",
        "type": "metaphor",
        "narration": payload["scenes"][2]["narration"],
        "title": "Metaphor",
        "elements": elements
        if elements is not None
        else [{"id": "label", "kind": "label", "x": 140, "y": 520, "text": "Add a metaphor"}],
        "moves": [{"target": "label", "to": {"opacity": 1}, "dur": 0.4, "at": 0.2}],
    }
    return payload


def test_metaphor_scene_validates() -> None:
    doc = ReelDoc.model_validate(_metaphor_reel())
    assert doc.scenes[2].type == "metaphor"


def test_metaphor_scene_requires_elements() -> None:
    try:
        require_valid_reel(_metaphor_reel(elements=[]))
    except ValueError as exc:
        assert "elements" in str(exc)
    else:
        raise AssertionError("expected ValueError for empty metaphor elements")


def test_validate_rejects_generated_metaphor() -> None:
    result = make_validate()(
        {
            "brief": {"topic": "hash map collisions", "audience": "intermediate", "target_seconds": 45},
            "reel": _metaphor_reel(),
        }
    )
    assert result["reel_valid"] is False
    assert any("metaphor" in err for err in result["validate_errors"])


def _visual_doc(visual: dict) -> dict:
    scenes = [
        {"id": "t", "type": "title", "narration": "A ball rolls down.", "headline": "H"},
        {
            "id": "k",
            "type": "keypoint",
            "narration": "In 1847 Cauchy wrote it down.",
            "term": "T",
            "definition": "D",
            "visual": visual,
        },
        {"id": "s", "type": "stat", "narration": "Big.", "value": "1", "label": "L"},
        {"id": "b", "type": "bullets", "narration": "Points.", "title": "P", "items": [{"label": "a", "text": "b"}]},
        {"id": "c", "type": "cta", "narration": "Follow.", "line1": "a", "line2": "b"},
    ]
    return {
        "meta": {"slug": "v", "brand": "C/", "handle": "@h", "category": "X", "title": "T", "hashtags": []},
        "scenes": scenes,
    }


def test_visual_block_accepts_valid_anchors() -> None:
    from kural.reel.schema import ReelDoc

    doc = ReelDoc.model_validate(
        _visual_doc({"camera": [{"move": "pushIn", "at": "word:Cauchy"}], "cues": [{"at": "word:1847", "do": "eraTicker", "value": "1847"}]})
    )
    assert doc.scenes[1].visual is not None


def test_visual_block_rejects_unknown_anchor() -> None:
    import pytest
    from pydantic import ValidationError

    from kural.reel.schema import ReelDoc

    with pytest.raises(ValidationError):
        ReelDoc.model_validate(_visual_doc({"camera": [{"move": "pushIn", "at": "word:missing"}]}))
