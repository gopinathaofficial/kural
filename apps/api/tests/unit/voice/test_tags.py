from kural.voice.tags import parse_tagged, strip_tags


def test_tags_parse_emotions_pauses_and_emphasis() -> None:
    text = (
        "[excited] This cache is fast. [pause 300ms] "
        "Keep going. [serious] Watch the lock. [emph]Never[/emph] skip it."
    )
    segments = parse_tagged(text)
    assert segments[0].emotion == "excited"
    assert "cache is fast" in segments[0].display
    assert any(seg.pause_ms == 300 for seg in segments)
    emph = [seg for seg in segments if seg.emphasis]
    assert emph
    assert emph[0].exaggeration_boost == 0.15
    serious = [seg for seg in segments if seg.emotion == "serious"]
    assert serious
    display = strip_tags(text)
    assert "[excited]" not in display
    assert "[pause" not in display
    assert "Never" in display
