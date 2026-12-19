from kural.kb.persona import DEFAULT_PERSONA, banned_hits


def test_banned_phrases_fail() -> None:
    text = "Let us delve into this game-changer and dive deep."
    hits = banned_hits(text, DEFAULT_PERSONA)
    assert "delve" in hits
    assert "game-changer" in hits
    assert "dive deep" in hits


def test_clean_draft_passes() -> None:
    hits = banned_hits("Hash maps stay fast while buckets stay short.", DEFAULT_PERSONA)
    assert hits == []
