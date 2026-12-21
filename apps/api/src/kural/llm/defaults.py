"""Canned FakeLLM responses so the studio can run without a DeepSeek key."""

from __future__ import annotations

from typing import Any

from kural.llm.fake import FakeLLM

FAKE_REEL: dict[str, Any] = {
    "meta": {
        "slug": "hash-map-collisions",
        "brand": "Kural",
        "handle": "@kural",
        "category": "TECH",
        "title": "Hash map collisions",
        "hashtags": ["#shorts", "#tech"],
        "voice": "af_heart",
        "speed": 1.1,
        "theme": "light",
        "hook": "Why can two keys share one bucket?",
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


def default_fake_responses() -> dict[str, Any]:
    return {
        "planner": {
            "sub_questions": [
                {
                    "id": "q1",
                    "question": "How does a hash map handle collisions?",
                    "perspective": "beginner confusion",
                    "search_queries": ["hash map collisions", "separate chaining"],
                },
                {
                    "id": "q2",
                    "question": "What is the load factor?",
                    "perspective": "interviewer",
                    "search_queries": ["hash map load factor", "rehash"],
                },
                {
                    "id": "q3",
                    "question": "When does probing fail?",
                    "perspective": "common misconception",
                    "search_queries": ["open addressing clustering"],
                },
                {
                    "id": "q4",
                    "question": "Why do interviewers ask about collisions?",
                    "perspective": "real-world example",
                    "search_queries": ["hash map interview collision"],
                },
            ]
        },
        "extract_notes": {
            "notes": [
                {
                    "claim": "A collision happens when two keys land in the same bucket.",
                    "evidence_quote": "Two different keys can land in the same bucket.",
                    "source_id": "src_placeholder",
                    "confidence": 0.9,
                }
            ]
        },
        "source_router": {"sources": ["web", "hn", "github", "stackoverflow"]},
        "inbox_draft": {
            "text": "Thanks for asking. Chaining keeps a short list in the bucket.",
            "kind": "question",
        },
        "analytics_insights": {
            "summary": "Fixture week: keep the current cadence.",
            "wins": ["Carousel reach held steady"],
            "losses": ["One late slot under-performed"],
            "recommendations": [
                {
                    "action": "Keep Tuesday evening for carousels",
                    "evidence": "Fixture metrics clustered there",
                    "expected_effect": "Stable reach",
                },
                {
                    "action": "Reuse curiosity-gap hooks",
                    "evidence": "Top posts used that hook type",
                    "expected_effect": "Higher early retention",
                },
                {
                    "action": "Avoid empty captions",
                    "evidence": "Low-view posts lacked a first line",
                    "expected_effect": "Fewer zero-view posts",
                },
            ],
        },
        "reflect": {"answered": True, "follow_up_query": None},
        "synthesizer": {
            "summary": "Hash maps resolve collisions with chaining or probing.",
            "key_facts": [
                {
                    "claim": "A collision happens when two keys land in the same bucket.",
                    "source_ids": ["src_placeholder"],
                },
                {
                    "claim": "A high load factor makes lookups more expensive.",
                    "source_ids": ["src_placeholder"],
                },
            ],
            "misconceptions": ["A hash map never has collisions."],
            "analogies": ["Buckets are mail slots."],
            "code_examples": [],
            "numbers_and_stats": [],
            "open_gaps": [],
        },
        "fact_checker": {
            "verdicts": [
                {"index": 0, "support": "supported", "reason": "quote matches"},
                {"index": 1, "support": "supported", "reason": "quote matches"},
            ]
        },
        "hook_generator": {
            "hooks": [
                {"style": "curiosity_gap", "text": "Why can two keys share one bucket?"},
                {"style": "contrarian", "text": "Collisions are not a bug."},
                {"style": "interview_question", "text": "How does a hash map handle collisions?"},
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
        "scene_regen": FAKE_REEL["scenes"][2],
        "beat_analyzer": {"scenes": []},
        "shot_planner": {"shots": []},
    }


def default_fake_llm() -> FakeLLM:
    return FakeLLM(default_fake_responses())
