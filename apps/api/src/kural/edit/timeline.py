"""Remap source-timeline words onto the edited output timeline."""

from __future__ import annotations

from kural.edit.schema import Edl, Word


def remap_words(edl: Edl) -> list[Word]:
    """Return kept words with start/end on the output clock.

    Output time is the cumulative duration of EDL segments. Words that fall
    outside every kept segment, or that are marked removed, are dropped.
    """
    kept = [word for word in edl.words if not word.removed]
    out: list[Word] = []
    cursor = 0.0
    for segment in edl.segments:
        src_in = float(segment.src_in)
        src_out = float(segment.src_out)
        span = max(0.0, src_out - src_in)
        for word in kept:
            mid = (float(word.start) + float(word.end)) / 2.0
            if mid < src_in or mid > src_out:
                continue
            local_start = max(0.0, float(word.start) - src_in)
            local_end = min(span, max(local_start, float(word.end) - src_in))
            out.append(
                Word(
                    w=word.w,
                    start=round(cursor + local_start, 3),
                    end=round(cursor + local_end, 3),
                    removed=False,
                    reason=None,
                )
            )
        cursor += span
    out.sort(key=lambda item: (item.start, item.end))
    return out


def output_duration(edl: Edl) -> float:
    return round(sum(max(0.0, seg.src_out - seg.src_in) for seg in edl.segments), 3)
