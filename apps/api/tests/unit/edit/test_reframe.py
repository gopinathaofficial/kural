"""Crop plan tracks a face at x=0.62 and respects the velocity clamp."""

from __future__ import annotations

import itertools

from kural.edit.reframe import MAX_SPEED_FRAC, crop_plan


def test_crop_center_tracks_offset_face() -> None:
    src_w, src_h = 1920, 1080
    faces = [
        {"t": i * 0.2, "boxes": [{"x": 0.52, "y": 0.22, "w": 0.20, "h": 0.36, "score": 0.9}]}
        for i in range(40)
    ]
    keys = crop_plan(faces, src_w, src_h, out="9x16")
    assert keys
    target = 0.62 * src_w
    settled = keys[-1]["cx"]
    assert abs(settled - target) / src_w <= 0.03

    max_step_per_s = MAX_SPEED_FRAC * src_w
    for prev, nxt in itertools.pairwise(keys):
        dt = max(1e-3, nxt["t"] - prev["t"])
        speed = abs(nxt["cx"] - prev["cx"]) / dt
        assert speed <= max_step_per_s + 1e-3
