from kural.voice.lexicon import apply_lexicon


def test_lexicon_whole_word_case_insensitive() -> None:
    spoken = apply_lexicon("Use k8s and JSON, not jsonp. SQL stays SQL.")
    assert "kubernetes" in spoken
    assert "jason" in spoken
    assert "jsonp" in spoken
    assert spoken.lower().count("sequel") == 2


def test_lexicon_does_not_change_captions() -> None:
    caption = "Ship the JSON API on k8s."
    spoken = apply_lexicon(caption)
    assert caption == "Ship the JSON API on k8s."
    assert spoken != caption
