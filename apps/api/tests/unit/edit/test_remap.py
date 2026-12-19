"""Removing sentence 3 drops those words from remapped captions."""

from __future__ import annotations

import itertools
import json
from pathlib import Path

from kural.edit.build import split_sentences, words_from_transcript
from kural.edit.schema import Edl, Segment
from kural.edit.timeline import remap_words

FIXTURE = Path(__file__).resolve().parents[2] / "fixtures" / "footage"


def test_remap_drops_removed_sentence_and_stays_monotonic() -> None:
    transcript = json.loads((FIXTURE / "transcript.json").read_text(encoding="utf-8"))
    words = words_from_transcript(transcript)
    sentences = split_sentences(words)
    target = sentences[3]
    for index in target["word_indexes"]:
        words[index].removed = True
        words[index].reason = "user"
    kept = [word for word in words if not word.removed]
    edl = Edl(
        media_id="fixture",
        words=words,
        segments=[Segment(src_in=kept[0].start, src_out=kept[-1].end)],
    )
    remapped = remap_words(edl)
    removed = {(words[index].w, round(words[index].start, 3)) for index in target["word_indexes"]}
    remapped_keys = {(word.w, round(word.start, 3)) for word in remapped}
    # Remapped times are on the output clock, so compare token identity + count.
    remapped_tokens = [word.w for word in remapped]
    for token, _start in removed:
        original_kept = sum(1 for word in words if word.w == token and not word.removed)
        assert remapped_tokens.count(token) == original_kept
    del remapped_keys
    starts = [word.start for word in remapped]
    assert starts == sorted(starts)
    for prev, nxt in itertools.pairwise(remapped):
        assert nxt.start >= prev.start
        assert nxt.end >= nxt.start
