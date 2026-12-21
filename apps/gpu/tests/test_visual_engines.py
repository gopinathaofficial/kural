from __future__ import annotations

import pytest

from kural_gpu.manager import ENGINES, VRAM_BUDGET_MB


def test_visual_engines_registered_within_budget() -> None:
    for name in ("depth", "matte", "video"):
        spec = ENGINES[name]
        assert spec["gpu"] is True
        assert 0 < spec["vram_mb"] <= VRAM_BUDGET_MB


def test_video_alone_fits_the_budget() -> None:
    assert ENGINES["video"]["vram_mb"] <= VRAM_BUDGET_MB


@pytest.mark.parametrize("engine,seconds,multiple", [("wan", 5.0, 4), ("ltx", 5.0, 8), ("ltx", 0.1, 8)])
def test_frame_count_matches_model_constraint(engine: str, seconds: float, multiple: int) -> None:
    from kural_gpu.engines.video import frame_count

    assert (frame_count(engine, seconds) - 1) % multiple == 0
    assert frame_count(engine, seconds) >= multiple + 1


def test_normalize_depth_stretches_range() -> None:
    np = pytest.importorskip("numpy")
    from kural_gpu.engines.depth import normalize_depth

    out = normalize_depth(np.linspace(10, 20, 100).reshape(10, 10))
    assert out.dtype == np.uint8 and out.min() == 0 and out.max() == 255
