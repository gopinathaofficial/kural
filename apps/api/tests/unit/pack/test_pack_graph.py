from kural.agents.pack.fakes import pack_fake_llm
from kural.agents.pack.graph import run_pack
from kural.assets.schema import PACK_FORMATS, parse_asset_doc
from kural.assets.validate.platform import validate
from kural.llm.defaults import default_fake_responses
from kural.llm.fake import FakeLLM

REPORT = {
    "summary": "Hash maps resolve collisions with chaining or probing.",
    "key_facts": [
        {"claim": "Collisions are resolved by chaining or open addressing.", "source_ids": ["s1"]}
    ],
    "misconceptions": [],
    "analogies": [],
    "code_examples": [],
    "numbers_and_stats": [],
    "open_gaps": [],
}


def test_pack_produces_all_seven_kinds() -> None:
    fake = pack_fake_llm()
    result = run_pack(
        "proj_test",
        list(PACK_FORMATS),
        None,
        chat=fake,
        reasoner=fake,
        report=REPORT,
        brief={"topic": "hash map collisions", "audience": "intermediate", "target_seconds": 45},
        persist=False,
    )
    drafts = result["drafts"]
    for kind in PACK_FORMATS:
        assert kind in drafts, kind
        parse_asset_doc(kind, drafts[kind])
        violations = validate(kind, drafts[kind])
        hard = [item for item in violations if item.code not in {"x.video.duration"}]
        assert hard == [], (kind, hard)


def test_critic_retry_loop_is_bounded_at_two() -> None:
    responses = default_fake_responses()
    from kural.agents.pack.fakes import (
        FAKE_ALT,
        FAKE_BLOG,
        FAKE_CAROUSEL,
        FAKE_CRITIC_FAIL,
        FAKE_IMAGE_POST,
        FAKE_LINKEDIN,
        FAKE_THREAD,
        FAKE_YT,
    )

    responses.update(
        {
            "pack_carousel": FAKE_CAROUSEL,
            "pack_image_post": FAKE_IMAGE_POST,
            "pack_thread": FAKE_THREAD,
            "pack_linkedin": FAKE_LINKEDIN,
            "pack_yt_long": FAKE_YT,
            "pack_blog": FAKE_BLOG,
            "pack_critic": FAKE_CRITIC_FAIL,
            "pack_alt": FAKE_ALT,
        }
    )
    fake = FakeLLM(responses)
    result = run_pack(
        "proj_retry",
        ["carousel"],
        None,
        chat=fake,
        reasoner=fake,
        report=REPORT,
        brief={"topic": "hash map collisions", "audience": "intermediate"},
        persist=False,
    )
    attempts = result["attempts"]["carousel"]
    assert attempts <= 3
    writer_calls = fake.nodes.count("pack_carousel")
    assert writer_calls <= 3
