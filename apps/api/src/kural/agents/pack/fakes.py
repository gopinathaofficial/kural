"""Deterministic pack documents for FakeLLM and unit tests."""

from __future__ import annotations

from typing import Any

from kural.llm.defaults import default_fake_responses
from kural.llm.fake import FakeLLM

HANDLE = "@gopinath"
CTA = "Follow @gopinath for daily tech you can actually use."


def _slide(
    kind: str,
    title: str,
    *,
    body: str | None = None,
    bullets: list[str] | None = None,
    **extra: Any,
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "kind": kind,
        "title": title,
        "body": body,
        "bullets": bullets or [],
        "alt": "",
    }
    payload.update(extra)
    return payload


FAKE_CAROUSEL: dict[str, Any] = {
    "slides": [
        _slide("cover", "Hash maps hide collisions", body="Two keys can share one bucket."),
        _slide(
            "concept",
            "A collision is a clash",
            body="The hash maps two keys onto the same slot.",
        ),
        _slide(
            "code",
            "Resize when load grows",
            code={
                "lang": "python",
                "lines": ["if load > 0.75:", "    grow_and_rehash()"],
                "highlight": [1],
            },
        ),
        _slide(
            "diagram",
            "Buckets hold entries",
            diagram={
                "nodes": [
                    {"id": "k", "label": "Key"},
                    {"id": "b", "label": "Bucket"},
                ],
                "edges": [{"from": "k", "to": "b"}],
            },
        ),
        _slide(
            "list",
            "Keep lookups cheap",
            bullets=["Spread keys", "Watch load factor", "Resize early"],
        ),
        _slide(
            "compare",
            "Chaining vs probing",
            compare={
                "left": {"title": "Chaining", "items": ["list in bucket"]},
                "right": {"title": "Probing", "items": ["scan forward"]},
            },
        ),
        _slide("recap", "Collisions are normal", bullets=["Spread keys", "Resize on load"]),
        _slide("cta", "Use this tomorrow", body=CTA),
    ],
    "caption": "Hash map collisions, explained simply.",
    "hashtags": ["#tech", "#coding", "#python"],
}

FAKE_IMAGE_POST: dict[str, Any] = {
    "template": "code_card",
    "slide": _slide(
        "code",
        "Resize the table",
        code={"lang": "python", "lines": ["grow_and_rehash()"], "highlight": [0]},
    ),
    "caption": "When load grows, rehash.",
    "hashtags": ["#python", "#tech"],
    "size": "1080x1350",
}

FAKE_THREAD: dict[str, Any] = {
    "posts": [
        {
            "text": "1/ Two keys can land in the same hash bucket. That clash is a collision.",
            "media": "none",
        },
        {
            "text": "2/ Chaining keeps a short list in the bucket. Probing walks forward.",
            "media": "code_card",
        },
        {"text": f"3/ {CTA}", "media": "none"},
    ]
}

FAKE_LINKEDIN: dict[str, Any] = {
    "hook_line": "Hash maps stay fast only while buckets stay short.",
    "text": (
        "Hash maps stay fast only while buckets stay short.\n\n"
        "A collision is normal. The fix is a good hash plus a resize when load grows.\n\n"
        "Keep chains short and lookups stay close to constant time.\n\n"
        "#software #backend #python #hashmaps"
    ),
    "attach": "document",
}

FAKE_YT: dict[str, Any] = {
    "title": "How hash maps handle collisions",
    "description": (
        "Chapters and sources for a practical hash map walkthrough.\n0:00 Intro\n1:20 Collisions"
    ),
    "chapters": [
        {"t": "0:00", "title": "Intro"},
        {"t": "1:20", "title": "Collisions"},
        {"t": "3:00", "title": "Chaining"},
        {"t": "5:00", "title": "Probing"},
        {"t": "7:00", "title": "Resize"},
        {"t": "9:00", "title": "Takeaway"},
    ],
    "script": [
        {
            "title": "Intro",
            "narration": "Hash maps look simple until keys collide.",
            "visual": "title card",
        },
        {
            "title": "Collisions",
            "narration": "Two keys can share one bucket.",
            "visual": "bucket diagram",
        },
    ],
    "broll_notes": ["bucket animation"],
    "tags": ["hashmap", "python", "computerscience"],
}

FAKE_BLOG: dict[str, Any] = {
    "title": "How hash maps handle collisions",
    "slug": "hash-map-collisions",
    "markdown": (
        "# How hash maps handle collisions\n\n"
        "## Why collisions happen\n\n"
        "A hash map stores keys in buckets. Two keys can share one bucket.\n\n"
        "## Chaining and probing\n\n"
        "Chaining keeps a list. Probing walks forward to the next open slot.\n\n"
        "## Sources\n\n"
        "- Research report\n"
    ),
    "meta_description": "A practical explanation of hash map collisions.",
}

FAKE_CRITIC_PASS: dict[str, Any] = {
    "hook": 9,
    "accuracy": 9,
    "clarity": 8,
    "format_fit": 8,
    "brand_voice": 8,
    "notes": "Ship it.",
}

FAKE_CRITIC_FAIL: dict[str, Any] = {
    "hook": 4,
    "accuracy": 8,
    "clarity": 8,
    "format_fit": 8,
    "brand_voice": 8,
    "notes": "Hook is weak.",
}

FAKE_ALT: dict[str, Any] = {
    "items": [
        {
            "index": i,
            "alt": f"Slide {i + 1} showing a hash map teaching graphic with the title text.",
        }
        for i in range(10)
    ]
}

FAKE_THUMB: dict[str, Any] = {
    "variants": [
        {"hook_text": "Keys collide", "layout": "big_text", "format": "youtube"},
        {"hook_text": "Fix the bucket", "layout": "split", "format": "youtube"},
        {"hook_text": "Resize early", "layout": "face_left", "format": "youtube"},
    ]
}


def pack_fake_responses() -> dict[str, Any]:
    responses = default_fake_responses()
    responses.update(
        {
            "pack_carousel": FAKE_CAROUSEL,
            "pack_image_post": FAKE_IMAGE_POST,
            "pack_thread": FAKE_THREAD,
            "pack_linkedin": FAKE_LINKEDIN,
            "pack_yt_long": FAKE_YT,
            "pack_blog": FAKE_BLOG,
            "pack_critic": FAKE_CRITIC_PASS,
            "pack_alt": FAKE_ALT,
            "pack_thumbnail": FAKE_THUMB,
        }
    )
    return responses


def pack_fake_llm() -> FakeLLM:
    return FakeLLM(pack_fake_responses())
