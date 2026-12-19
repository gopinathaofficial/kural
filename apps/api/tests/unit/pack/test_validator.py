from kural.assets.validate.platform import validate, x_weighted_length


def test_x_url_weighting_counts_urls_as_23() -> None:
    text = "see https://example.com/very/long/path/that/is/way/more/than/twenty/three"
    assert x_weighted_length(text) == len("see ") + 23
    long_url = "https://example.com/" + ("a" * 300)
    violations = validate(
        "thread",
        {
            "posts": [
                {"text": f"1/ hook {long_url}", "media": "none"},
                {"text": "2/ middle", "media": "none"},
                {"text": "3/ Follow @gopinath", "media": "none"},
            ]
        },
    )
    assert not any(item.code == "x.length" for item in violations)

    too_long = "x" * 281
    bad = validate(
        "thread",
        {
            "posts": [
                {"text": too_long, "media": "none"},
                {"text": "2/ middle", "media": "none"},
                {"text": "3/ end", "media": "none"},
            ]
        },
    )
    assert any(item.code == "x.length" for item in bad)


def test_instagram_hashtags_above_30() -> None:
    tags = [f"#t{i}" for i in range(31)]
    violations = validate(
        "carousel",
        {
            "slides": [
                {"kind": "cover", "title": "Hook", "alt": "cover"},
                {"kind": "recap", "title": "Recap", "alt": "recap"},
                {"kind": "cta", "title": "CTA", "alt": "cta"},
            ],
            "caption": "caption",
            "hashtags": tags,
        },
    )
    assert any(item.code == "ig.hashtags" for item in violations)


def test_linkedin_and_youtube_limits() -> None:
    li = validate("linkedin", {"text": "x" * 3001, "hook_line": "hi", "attach": "none"})
    assert any(item.code in {"schema", "li.length"} for item in li)
    yt = validate(
        "yt_long",
        {
            "title": "t" * 101,
            "description": "d",
            "chapters": [],
            "script": [],
            "broll_notes": [],
            "tags": [],
        },
    )
    assert any(item.code in {"schema", "yt.title"} for item in yt)


def test_alt_text_required() -> None:
    violations = validate(
        "carousel",
        {
            "slides": [
                {"kind": "cover", "title": "Hook", "alt": ""},
                {"kind": "recap", "title": "Recap", "alt": "ok"},
                {"kind": "cta", "title": "CTA", "alt": "ok"},
            ],
            "caption": "c",
            "hashtags": ["#tech"],
        },
    )
    assert any(item.code == "alt.missing" for item in violations)
