# ruff: noqa: E501
import json

import numpy as np
from PIL import Image

from kural.visuals.assets.cache import AssetCache
from kural.visuals.qa import caption_contrast, check_still, is_blank, license_report


def _frame(bg: int, text: int | None = None, edge: bool = False) -> Image.Image:
    a = np.full((1920, 1080, 3), bg, dtype=np.uint8)
    a[::7] += 3  # texture so it is not flat
    if text is not None:
        a[1450:1500, 200:880] = text
    if edge:
        a[:, :20] = 255
        a[:, 20:40] = 0
    return Image.fromarray(a)


def test_blank_detection() -> None:
    assert is_blank(Image.fromarray(np.zeros((100, 100, 3), dtype=np.uint8)))
    assert not is_blank(_frame(40, 255))


def test_caption_contrast_flags_low_contrast_text(tmp_path) -> None:
    good = _frame(10, 255)
    bad = _frame(200, 235)
    assert caption_contrast(good) > 4.5
    assert caption_contrast(bad) < 4.5
    bad.save(tmp_path / "bad.png")
    assert any("contrast" in p for p in check_still(tmp_path / "bad.png"))


def test_side_margin_content_flagged(tmp_path) -> None:
    _frame(30, 255, edge=True).save(tmp_path / "edge.png")
    assert "content touches the side margins" in check_still(tmp_path / "edge.png")


def test_license_report_requires_manifest_license_and_credit(tmp_path) -> None:
    cache = AssetCache(tmp_path / "assets")
    cache.put("a", file="a.jpg", license="Public domain")
    cache.put("b", file="b.jpg", license="CC BY-SA 4.0", credit=None)
    cache.put("c", file="c.jpg", license="CC BY 4.0", credit="Photo by X, CC BY 4.0")
    def reel(name):
        return {"scenes": [{"id": "s", "visual": {"backdrop": {"kind": "archive", "src": f"assets/{name}"}}}]}
    assert license_report(reel("a.jpg"), tmp_path)["passed"]
    assert not license_report(reel("b.jpg"), tmp_path)["passed"]
    assert license_report(reel("c.jpg"), tmp_path)["passed"]
    assert not license_report(reel("zzz.jpg"), tmp_path)["passed"]
    json.dumps(license_report(reel("a.jpg"), tmp_path))
