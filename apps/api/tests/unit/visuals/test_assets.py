# ruff: noqa: E501
import asyncio
from pathlib import Path
from typing import Any

import pytest

from kural.visuals.assets.cache import AssetCache, content_key
from kural.visuals.assets.commons import license_allowed, needs_attribution, resolve_portrait
from kural.visuals.assets.presets import STYLE_PRESETS, build_prompt


@pytest.mark.parametrize(
    "name,ok",
    [
        ("Public domain", True),
        ("CC0", True),
        ("CC BY 4.0", True),
        ("CC BY-SA 3.0", True),
        ("CC BY-NC 4.0", False),
        ("CC BY-ND 2.0", False),
        ("All rights reserved", False),
        ("", False),
        (None, False),
    ],
)
def test_license_gate(name: str | None, ok: bool) -> None:
    assert license_allowed(name) is ok


def test_attribution_only_for_cc_by() -> None:
    assert needs_attribution("CC BY-SA 4.0")
    assert not needs_attribution("Public domain")


class FakeHttp:
    def __init__(self, license_name: str) -> None:
        self.license_name = license_name

    async def get_json(self, url: str, params: dict[str, Any]) -> dict[str, Any]:
        action = params.get("action")
        if action == "wbsearchentities":
            return {"search": [{"id": "Q1", "label": "Cauchy"}]}
        if action == "wbgetentities":
            return {"entities": {"Q1": {"claims": {"P18": [{"mainsnak": {"datavalue": {"value": "Cauchy.jpg"}}}]}}}}
        return {
            "query": {
                "pages": {
                    "1": {
                        "imageinfo": [
                            {
                                "thumburl": "https://upload.example/c.jpg",
                                "descriptionurl": "https://commons.example/File:Cauchy.jpg",
                                "extmetadata": {
                                    "LicenseShortName": {"value": self.license_name},
                                    "Artist": {"value": '<a href="x">Painter</a>'},
                                },
                            }
                        ]
                    }
                }
            }
        }


def test_resolve_portrait_accepts_public_domain() -> None:
    asset = asyncio.run(resolve_portrait("Cauchy", FakeHttp("Public domain")))
    assert asset is not None
    assert asset.artist == "Painter"
    assert asset.credit is None


def test_resolve_portrait_credits_cc_by() -> None:
    asset = asyncio.run(resolve_portrait("Cauchy", FakeHttp("CC BY-SA 4.0")))
    assert asset is not None and asset.credit and "Painter" in asset.credit


def test_resolve_portrait_rejects_noncommercial() -> None:
    assert asyncio.run(resolve_portrait("Cauchy", FakeHttp("CC BY-NC 4.0"))) is None


def test_cache_roundtrip_and_missing_file(tmp_path: Path) -> None:
    cache = AssetCache(tmp_path)
    key = content_key("commons", "cauchy")
    f = cache.path_for(key, "jpg")
    f.write_bytes(b"x")
    cache.put(key, file=f.name, license="Public domain", credit=None)
    assert cache.get(key) is not None
    assert cache.missing_license([key]) == []
    f.unlink()
    assert cache.get(key) is None
    assert cache.missing_license(["nope"]) == ["nope"]


def test_presets_build_prompt() -> None:
    assert "cinematic" in STYLE_PRESETS
    assert build_prompt("a ball", "engraving").startswith("a ball, antique steel engraving")
