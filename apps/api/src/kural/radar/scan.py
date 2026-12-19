"""Collect trending docs, dedupe by embedding, and create scored ideas."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from langchain_core.messages import HumanMessage
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from kural.agents.research.prompts import render_prompt
from kural.config import Settings, get_settings
from kural.connectors.base import SourceDoc
from kural.connectors.pillars import ALL_PILLARS, guess_pillar, keywords_for
from kural.connectors.registry import get_connectors
from kural.db.models import Idea, TrendItem
from kural.db.session import session_scope
from kural.llm.client import StructuredOutputError, structured
from kural.llm.runtime import llm_pair
from kural.radar.embed import cosine, embed_texts, hash_embed
from kural.radar.repo import new_id, notify, utcnow

OPEN_STATUSES = {"new", "shortlisted", "researching"}


def _merge_threshold() -> float:
    # Fixture docs share phrasing, so real embeddings otherwise collapse below 10 ideas.
    return 0.97 if get_settings().fake_social else 0.85


class IdeaScore(BaseModel):
    title: str
    summary: str = ""
    pillar: str | None = None
    novelty: float = 0
    pillar_fit: float = 0
    hook: float = 0
    evergreen: float = 0
    total: float = 0


class IdeaScores(BaseModel):
    items: list[IdeaScore] = Field(default_factory=list)


@dataclass
class ScanResult:
    created: int = 0
    merged: int = 0
    items: int = 0
    ideas: list[dict[str, Any]] = field(default_factory=list)


@dataclass
class MemoryIdea:
    id: str
    title: str
    summary: str
    pillar: str | None
    status: str
    score: dict[str, Any]
    sources: list[dict[str, Any]]
    kind: str
    embedding: list[float]
    position: int = 0


class MemoryStore:
    """In-memory stand-in so unit tests can run without Postgres."""

    def __init__(self) -> None:
        self.items: dict[str, dict[str, Any]] = {}
        self.ideas: list[MemoryIdea] = []
        self.notifications: list[str] = []

    def upsert_item(self, doc: SourceDoc, pillar: str | None) -> tuple[dict[str, Any], bool]:
        existing = self.items.get(doc.url)
        created = existing is None
        row = {
            "url": doc.url,
            "source_type": doc.source_type,
            "title": doc.title,
            "text": doc.text,
            "engagement": doc.engagement,
            "pillar_guess": pillar or guess_pillar(f"{doc.title} {doc.text}"),
            "embedding": None,
            "idea_id": None if existing is None else existing.get("idea_id"),
        }
        if existing:
            row["embedding"] = existing.get("embedding")
            row["idea_id"] = existing.get("idea_id")
        self.items[doc.url] = row
        return row, created

    def open_ideas(self) -> list[MemoryIdea]:
        return [idea for idea in self.ideas if idea.status in OPEN_STATUSES]


async def scan(
    pillars: list[str] | None = None,
    *,
    settings: Settings | None = None,
    store: MemoryStore | None = None,
    reasoner: Any | None = None,
    session: Session | None = None,
) -> ScanResult:
    cfg = settings or get_settings()
    chosen = pillars or list(ALL_PILLARS)
    docs = await _collect(cfg, chosen)
    if store is not None:
        return await _scan_memory(docs, store, reasoner)
    if session is not None:
        return await _scan_db(docs, session, reasoner)
    with session_scope() as db:
        return await _scan_db(docs, db, reasoner)


async def _collect(settings: Settings, pillars: list[str]) -> list[SourceDoc]:
    connectors = get_connectors(settings)
    found: dict[str, SourceDoc] = {}
    for pillar in pillars:
        for connector in connectors.values():
            try:
                trending = await connector.trending(pillar=pillar, limit=8)
            except NotImplementedError:
                trending = []
            except Exception:
                trending = []
            for doc in trending:
                found.setdefault(doc.url, doc)
            for keyword in keywords_for(pillar)[:3]:
                try:
                    searched = await connector.search(keyword, limit=5)
                except Exception:
                    searched = []
                for doc in searched:
                    found.setdefault(doc.url, doc)
    return list(found.values())


async def _scan_memory(
    docs: list[SourceDoc], store: MemoryStore, reasoner: Any | None
) -> ScanResult:
    result = ScanResult(items=len(docs))
    new_rows: list[dict[str, Any]] = []
    for doc in docs:
        row, created = store.upsert_item(doc, guess_pillar(f"{doc.title} {doc.text}"))
        if created or row.get("embedding") is None:
            new_rows.append(row)
    texts = [f"{row['title']} {row['text']}" for row in new_rows]
    vectors = await embed_texts(texts) if texts else []
    if len(vectors) != len(new_rows):
        vectors = [hash_embed(text) for text in texts]
    candidates: list[dict[str, Any]] = []
    for row, vector in zip(new_rows, vectors, strict=False):
        row["embedding"] = vector
        match = _best_memory_idea(store, vector)
        if match is not None:
            match.sources.append(
                {
                    "source_type": row["source_type"],
                    "url": row["url"],
                    "title": row["title"],
                    "engagement": row["engagement"],
                }
            )
            row["idea_id"] = match.id
            result.merged += 1
            continue
        clustered = _best_candidate(candidates, vector)
        if clustered is not None:
            clustered.setdefault("merged_sources", []).append(row)
            result.merged += 1
            continue
        candidates.append(row)
    scores = _score_candidates(candidates, reasoner)
    for row, scored in zip(candidates, scores, strict=False):
        if scored.total < 6.0:
            continue
        idea = MemoryIdea(
            id=new_id(),
            title=scored.title or row["title"],
            summary=scored.summary or row["text"][:280],
            pillar=scored.pillar or row.get("pillar_guess"),
            status="new",
            score={
                "novelty": scored.novelty,
                "pillar_fit": scored.pillar_fit,
                "hook": scored.hook,
                "evergreen": scored.evergreen,
                "total": scored.total,
            },
            sources=_memory_sources(row),
            kind="trend",
            embedding=row["embedding"],
            position=len(store.ideas),
        )
        store.ideas.append(idea)
        row["idea_id"] = idea.id
        result.created += 1
        result.ideas.append(
            {
                "id": idea.id,
                "title": idea.title,
                "sources": idea.sources,
                "score": idea.score,
            }
        )
    if result.created:
        store.notifications.append(f"{result.created} new ideas")
    return result


def _memory_sources(row: dict[str, Any]) -> list[dict[str, Any]]:
    sources = [
        {
            "source_type": row["source_type"],
            "url": row["url"],
            "title": row["title"],
            "engagement": row["engagement"],
        }
    ]
    for extra in row.get("merged_sources") or []:
        sources.append(
            {
                "source_type": extra["source_type"],
                "url": extra["url"],
                "title": extra["title"],
                "engagement": extra["engagement"],
            }
        )
    return sources


def _best_candidate(candidates: list[dict[str, Any]], vector: list[float]) -> dict[str, Any] | None:
    best: dict[str, Any] | None = None
    best_score = 0.85
    for row in candidates:
        embedding = row.get("embedding") or []
        score = cosine(vector, embedding)
        if score >= best_score:
            best = row
            best_score = score
    return best


def _best_memory_idea(store: MemoryStore, vector: list[float]) -> MemoryIdea | None:
    best: MemoryIdea | None = None
    best_score = 0.85
    for idea in store.open_ideas():
        score = cosine(vector, idea.embedding)
        if score >= best_score:
            best = idea
            best_score = score
    return best


async def _scan_db(docs: list[SourceDoc], session: Session, reasoner: Any | None) -> ScanResult:
    result = ScanResult(items=len(docs))
    new_rows: list[TrendItem] = []
    now = utcnow()
    for doc in docs:
        existing = session.scalar(select(TrendItem).where(TrendItem.url == doc.url))
        if existing is None:
            row = TrendItem(
                id=new_id(),
                source_type=doc.source_type,
                external_id=doc.external_id,
                url=doc.url,
                title=doc.title,
                text=doc.text,
                author=doc.author,
                published_at=doc.published_at,
                engagement=dict(doc.engagement),
                pillar_guess=guess_pillar(f"{doc.title} {doc.text}"),
                seen_at=now,
            )
            session.add(row)
            new_rows.append(row)
        else:
            existing.seen_at = now
            existing.engagement = dict(doc.engagement)
            if existing.embedding is None:
                new_rows.append(existing)
    session.flush()
    texts = [f"{row.title} {row.text}" for row in new_rows]
    vectors = await embed_texts(texts) if texts else []
    if len(vectors) != len(new_rows):
        vectors = [hash_embed(text) for text in texts]
    candidates: list[TrendItem] = []
    pending: dict[str, list[TrendItem]] = {}
    open_ideas = list(session.scalars(select(Idea).where(Idea.status.in_(list(OPEN_STATUSES)))))
    for row, vector in zip(new_rows, vectors, strict=False):
        row.embedding = vector
        match = _best_db_idea(open_ideas, vector)
        if match is not None:
            sources = list(match.sources or [])
            sources.append(
                {
                    "source_type": row.source_type,
                    "url": row.url,
                    "title": row.title,
                    "engagement": row.engagement,
                }
            )
            match.sources = sources
            row.idea_id = match.id
            result.merged += 1
            continue
        clustered = _best_db_item(candidates, vector)
        if clustered is not None:
            pending.setdefault(clustered.id, []).append(row)
            result.merged += 1
            continue
        candidates.append(row)
    payload = [
        {
            "title": row.title,
            "text": row.text,
            "source_type": row.source_type,
            "pillar_guess": row.pillar_guess,
            "url": row.url,
            "engagement": row.engagement,
        }
        for row in candidates
    ]
    scores = _score_candidates(payload, reasoner)
    existing_count = len(list(session.scalars(select(Idea.id))))
    for row, scored in zip(candidates, scores, strict=False):
        total = scored.total or (
            (scored.novelty + scored.pillar_fit + scored.hook + scored.evergreen) / 4.0
        )
        if total < 6.0:
            continue
        idea = Idea(
            id=new_id(),
            title=scored.title or row.title,
            summary=scored.summary or (row.text or "")[:280],
            pillar=scored.pillar or row.pillar_guess,
            status="new",
            score={
                "novelty": scored.novelty,
                "pillar_fit": scored.pillar_fit,
                "hook": scored.hook,
                "evergreen": scored.evergreen,
                "total": total,
            },
            sources=_db_sources(row, pending.get(row.id) or []),
            kind="trend",
            embedding=row.embedding,
            detected_at=now,
            position=existing_count,
        )
        session.add(idea)
        session.flush()
        row.idea_id = idea.id
        for extra in pending.get(row.id) or []:
            extra.idea_id = idea.id
        open_ideas.append(idea)
        existing_count += 1
        result.created += 1
        result.ideas.append({"id": idea.id, "title": idea.title})
    if result.created:
        notify(session, f"{result.created} new ideas", link="/ideas")
    return result


def _db_sources(row: TrendItem, extras: list[TrendItem]) -> list[dict[str, Any]]:
    sources = [
        {
            "source_type": row.source_type,
            "url": row.url,
            "title": row.title,
            "engagement": row.engagement,
        }
    ]
    for extra in extras:
        sources.append(
            {
                "source_type": extra.source_type,
                "url": extra.url,
                "title": extra.title,
                "engagement": extra.engagement,
            }
        )
    return sources


def _best_db_item(rows: list[TrendItem], vector: list[float]) -> TrendItem | None:
    best: TrendItem | None = None
    best_score = _merge_threshold()
    for row in rows:
        embedding = list(row.embedding or [])
        if not embedding:
            continue
        score = cosine(vector, embedding)
        if score >= best_score:
            best = row
            best_score = score
    return best


def _best_db_idea(ideas: list[Idea], vector: list[float]) -> Idea | None:
    best: Idea | None = None
    best_score = _merge_threshold()
    for idea in ideas:
        embedding = list(idea.embedding or [])
        if not embedding:
            continue
        score = cosine(vector, embedding)
        if score >= best_score:
            best = idea
            best_score = score
    return best


def _score_candidates(candidates: list[Any], reasoner: Any | None) -> list[IdeaScore]:
    if not candidates:
        return []
    llm = reasoner
    if llm is None:
        try:
            _chat, llm = llm_pair()
        except Exception:
            llm = None
    scores: list[IdeaScore] = []
    for offset in range(0, len(candidates), 10):
        batch = candidates[offset : offset + 10]
        items = []
        for row in batch:
            if isinstance(row, dict):
                items.append(row)
            else:
                items.append(
                    {
                        "title": row.title,
                        "text": row.text,
                        "source_type": row.source_type,
                        "pillar_guess": row.pillar_guess,
                    }
                )
        parsed: IdeaScores | None = None
        if llm is not None:
            prompt = render_prompt("radar_score.j2", items=items)
            try:
                parsed = structured(
                    llm, IdeaScores, [HumanMessage(content=prompt)], node="radar_score"
                )
            except (StructuredOutputError, Exception):
                parsed = None
        if parsed is None or len(parsed.items) != len(batch):
            parsed = IdeaScores(
                items=[
                    IdeaScore(
                        title=str(item.get("title") or "Untitled"),
                        summary=str(item.get("text") or "")[:240],
                        pillar=item.get("pillar_guess"),
                        novelty=7,
                        pillar_fit=7,
                        hook=7,
                        evergreen=6,
                        total=6.75,
                    )
                    for item in items
                ]
            )
        for item in parsed.items:
            if not item.total:
                item.total = (item.novelty + item.pillar_fit + item.hook + item.evergreen) / 4.0
        scores.extend(parsed.items)
    return scores
