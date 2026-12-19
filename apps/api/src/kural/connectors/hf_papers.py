"""Hugging Face daily papers API."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from kural.config import Settings
from kural.connectors.base import SourceDoc
from kural.connectors.fixtures import load_fixture_docs
from kural.connectors.http import get_json, new_client
from kural.connectors.parse import as_int, clip, parse_datetime

DAILY = "https://huggingface.co/api/daily_papers"


class HfPapersConnector:
    source_type = "hf_papers"

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    async def search(
        self, query: str, *, since: datetime | None = None, limit: int = 10
    ) -> list[SourceDoc]:
        del since
        docs = await self.trending(limit=50)
        needle = query.lower()
        matched = [doc for doc in docs if needle in doc.title.lower() or needle in doc.text.lower()]
        return (matched or docs)[:limit]

    async def fetch(self, external_id_or_url: str) -> SourceDoc:
        docs = await self.trending(limit=50)
        for doc in docs:
            if external_id_or_url in {doc.external_id, doc.url}:
                return doc
        if docs:
            return docs[0]
        raise LookupError(external_id_or_url)

    async def trending(self, *, pillar: str | None = None, limit: int = 20) -> list[SourceDoc]:
        del pillar
        if self.settings.fake_social:
            return load_fixture_docs("hf_papers", kind="trending")[:limit]
        async with new_client() as client:
            payload = await get_json(client, DAILY)
        rows = payload if isinstance(payload, list) else payload.get("papers") or []
        return [_paper(row) for row in rows if isinstance(row, dict)][:limit]


def _paper(row: dict[str, Any]) -> SourceDoc:
    nested = row.get("paper")
    paper: dict[str, Any] = nested if isinstance(nested, dict) else row
    ident = str(paper.get("id") or row.get("id") or "")
    title = str(paper.get("title") or row.get("title") or ident)
    return SourceDoc(
        source_type="hf_papers",
        external_id=ident,
        url=f"https://huggingface.co/papers/{ident}" if ident else str(row.get("url") or ""),
        title=title,
        text=clip(str(paper.get("summary") or paper.get("abstract") or "")),
        author=_authors(paper),
        published_at=parse_datetime(paper.get("publishedAt") or row.get("publishedAt")),
        engagement={"upvotes": as_int(paper.get("upvotes") or row.get("upvotes"))},
        raw=row,
    )


def _authors(paper: dict[str, Any]) -> str | None:
    authors = paper.get("authors") or []
    names: list[str] = []
    for item in authors[:4]:
        if isinstance(item, dict):
            names.append(str(item.get("name") or item.get("user", {}).get("fullname") or ""))
        else:
            names.append(str(item))
    joined = ", ".join(name for name in names if name)
    return joined or None
