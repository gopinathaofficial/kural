# ruff: noqa: E501
"""Wikidata -> Wikimedia Commons portrait lookup with a hard license gate."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Protocol

USER_AGENT = "kural-visuals/0.1 (local content studio; contact via repo owner)"
WIKIDATA = "https://www.wikidata.org/w/api.php"
COMMONS = "https://commons.wikimedia.org/w/api.php"

_BLOCKED = re.compile(r"\bNC\b|\bND\b|non-?commercial|no[- ]?deriv|all rights reserved|fair use|unknown", re.I)
_ALLOWED = re.compile(r"public domain|\bPD\b|CC0|CC[- ]BY(?![- ]*(NC|ND))|CC[- ]BY[- ]SA|GFDL|attribution", re.I)
_ATTRIBUTION_REQUIRED = re.compile(r"CC[- ]BY|GFDL|attribution", re.I)


def license_allowed(name: str | None) -> bool:
    """Hard gate: reject NC/ND/unknown/all-rights-reserved; accept PD, CC0, CC BY, CC BY-SA."""
    if not name or _BLOCKED.search(name):
        return False
    return bool(_ALLOWED.search(name))


def needs_attribution(name: str | None) -> bool:
    return bool(name and _ATTRIBUTION_REQUIRED.search(name))


def strip_html(value: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", value or "")).strip()


@dataclass(frozen=True)
class CommonsAsset:
    entity: str
    title: str
    file_url: str
    page_url: str
    license: str
    artist: str
    credit: str | None


class Http(Protocol):
    async def get_json(self, url: str, params: dict[str, Any]) -> dict[str, Any]: ...


def build_credit(title: str, artist: str, license_name: str, page_url: str) -> str | None:
    if not needs_attribution(license_name):
        return None
    who = artist or "unknown author"
    return f'"{title}" by {who}, {license_name}, via Wikimedia Commons ({page_url})'


async def resolve_portrait(query: str, http: Http, *, width: int = 1600) -> CommonsAsset | None:
    """Find the main image of the best Wikidata match. Returns None when nothing license-safe exists."""
    found = await http.get_json(
        WIKIDATA,
        {"action": "wbsearchentities", "search": query, "language": "en", "limit": 3, "format": "json"},
    )
    for hit in found.get("search", []):
        qid = hit.get("id")
        if not qid:
            continue
        ent = await http.get_json(
            WIKIDATA, {"action": "wbgetentities", "ids": qid, "props": "claims", "format": "json"}
        )
        claims = ((ent.get("entities") or {}).get(qid) or {}).get("claims") or {}
        p18 = claims.get("P18") or []
        if not p18:
            continue
        filename = (((p18[0].get("mainsnak") or {}).get("datavalue") or {}).get("value")) or ""
        if not filename:
            continue
        info = await http.get_json(
            COMMONS,
            {
                "action": "query",
                "titles": f"File:{filename}",
                "prop": "imageinfo",
                "iiprop": "url|extmetadata",
                "iiurlwidth": width,
                "iiextmetadatafilter": "LicenseShortName|Artist",
                "format": "json",
            },
        )
        pages = (info.get("query") or {}).get("pages") or {}
        page: dict[str, Any] = next(iter(pages.values()), {}) if isinstance(pages, dict) else {}
        ii = (page.get("imageinfo") or [{}])[0]
        meta = ii.get("extmetadata") or {}
        license_name = strip_html(((meta.get("LicenseShortName") or {}).get("value")) or "")
        if not license_allowed(license_name):
            continue
        artist = strip_html(((meta.get("Artist") or {}).get("value")) or "")[:120]
        url = ii.get("thumburl") or ii.get("url")
        if not url:
            continue
        page_url = ii.get("descriptionurl") or f"https://commons.wikimedia.org/wiki/File:{filename}"
        title = hit.get("label") or filename
        return CommonsAsset(
            entity=qid,
            title=title,
            file_url=url,
            page_url=page_url,
            license=license_name,
            artist=artist,
            credit=build_credit(title, artist, license_name, page_url),
        )
    return None


async def resolve_photo(query: str, http: Http, *, width: int = 1600) -> CommonsAsset | None:
    """Best openly licensed photo for a concept (a place, object or event) via Commons full-text search."""
    data = await http.get_json(
        COMMONS,
        {
            "action": "query",
            "generator": "search",
            "gsrsearch": f"{query} filetype:bitmap",
            "gsrnamespace": 6,
            "gsrlimit": 20,
            "prop": "imageinfo",
            "iiprop": "url|size|mime|extmetadata",
            "iiurlwidth": width,
            "iiextmetadatafilter": "LicenseShortName|Artist",
            "format": "json",
        },
    )
    pages = list(((data.get("query") or {}).get("pages") or {}).values())
    pages.sort(key=lambda p: p.get("index", 99))
    for page in pages:
        ii = (page.get("imageinfo") or [{}])[0]
        if ii.get("mime") not in {"image/jpeg", "image/png"}:
            continue
        if min(ii.get("width") or 0, ii.get("height") or 0) < 900:
            continue
        meta = ii.get("extmetadata") or {}
        license_name = strip_html(((meta.get("LicenseShortName") or {}).get("value")) or "")
        if not license_allowed(license_name):
            continue
        url = ii.get("thumburl") or ii.get("url")
        if not url:
            continue
        artist = strip_html(((meta.get("Artist") or {}).get("value")) or "")[:120]
        title = str(page.get("title") or query).removeprefix("File:").rsplit(".", 1)[0]
        page_url = ii.get("descriptionurl") or ""
        return CommonsAsset(
            entity=str(page.get("pageid") or ""),
            title=title,
            file_url=url,
            page_url=page_url,
            license=license_name,
            artist=artist,
            credit=build_credit(title, artist, license_name, page_url),
        )
    return None


class HttpxClient:
    """Real client: descriptive User-Agent (required by Wikimedia) and polite retry on 429."""

    def __init__(self) -> None:
        import httpx

        self._httpx = httpx

    async def get_json(self, url: str, params: dict[str, Any]) -> dict[str, Any]:
        import asyncio

        async with self._httpx.AsyncClient(headers={"User-Agent": USER_AGENT}, timeout=30) as client:
            for attempt in range(4):
                resp = await client.get(url, params=params)
                if resp.status_code != 429:
                    resp.raise_for_status()
                    result: dict[str, Any] = resp.json()
                    return result
                await asyncio.sleep(2 * (attempt + 1))
        raise RuntimeError("Wikimedia rate limited")

    async def get_bytes(self, url: str) -> bytes:
        async with self._httpx.AsyncClient(headers={"User-Agent": USER_AGENT}, timeout=60, follow_redirects=True) as client:
            resp = await client.get(url)
            resp.raise_for_status()
            return resp.content


async def fetch_portrait(
    query: str, cache: Any, http: HttpxClient | None = None, *, photo: bool = False,
) -> dict[str, Any] | None:
    """Resolve, download and cache a portrait (or, with ``photo``, a concept photo). Returns the entry or None."""
    from .cache import content_key

    key = content_key("commons-photo" if photo else "commons", query.lower().strip())
    cached = cache.get(key)
    if cached:
        return {"key": key, **cached}
    client = http or HttpxClient()
    asset = await (resolve_photo(query, client) if photo else resolve_portrait(query, client))
    if asset is None:
        return None
    ext = asset.file_url.rsplit(".", 1)[-1].lower().split("?")[0]
    ext = ext if ext in {"jpg", "jpeg", "png", "webp"} else "jpg"
    path = cache.path_for(key, ext)
    path.write_bytes(await client.get_bytes(asset.file_url))
    entry = cache.put(
        key,
        file=path.name,
        source="commons",
        query=query,
        entity=asset.entity,
        page=asset.page_url,
        license=asset.license,
        artist=asset.artist,
        credit=asset.credit,
    )
    return {"key": key, **entry}
