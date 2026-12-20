"""Researcher node: search, fetch, rank, extract notes, reflect. Fan-out target."""

from __future__ import annotations

import asyncio
import hashlib
import threading
from collections.abc import Callable, Coroutine
from typing import Any

from langchain_core.messages import HumanMessage

from kural.agents.research.prompts import render_prompt
from kural.agents.research.state import Note, NoteBatch, Reflection, Source, SubQ
from kural.config import get_settings
from kural.connectors.base import SOCIAL_SOURCE_TYPES, SourceDoc
from kural.connectors.registry import get_connectors
from kural.connectors.scoring import combined_score
from kural.llm.budget import BudgetExceeded, current_budget
from kural.llm.client import StructuredOutputError, structured
from kural.tools.fetch import FetchResult
from kural.tools.rank import chunk_text, rank_chunks
from kural.tools.search import SearchProvider, SearchResult, domain_of, normalize_url

FetchFn = Callable[[str], FetchResult]


def source_id_for(url: str) -> str:
    digest = hashlib.sha1(normalize_url(url).encode()).hexdigest()[:10]
    return f"src_{digest}"


def make_researcher(
    chat: Any,
    search: SearchProvider,
    fetch: FetchFn,
    *,
    max_parallel: int,
) -> Callable[[dict[str, Any]], dict[str, Any]]:
    gate = threading.BoundedSemaphore(max(1, max_parallel))

    def researcher(state: dict[str, Any]) -> dict[str, Any]:
        with gate:
            return _research_one(state, chat, search, fetch)

    return researcher


def _research_one(
    state: dict[str, Any],
    chat: Any,
    search: SearchProvider,
    fetch: FetchFn,
) -> dict[str, Any]:
    subq = SubQ.model_validate(state["subq"])
    queries = list(subq.search_queries)
    notes: list[Note] = []
    sources: list[Source] = []
    force_synth = False

    try:
        for _inner in range(2):
            found = _collect(subq, queries, search, fetch, sources)
            sources = found
            if sources and _budget_allows_llm():
                notes.extend(_extract(chat, subq, sources))
            if not _budget_allows_llm():
                break
            reflection = _reflect(chat, subq, notes)
            if reflection.answered or not reflection.follow_up_query:
                break
            queries = [reflection.follow_up_query]
    except BudgetExceeded:
        force_synth = True

    payload: dict[str, Any] = {
        "notes": [note.model_dump() for note in notes],
        "sources": [source.model_dump() for source in sources],
        "visited": ["researcher"],
    }
    if force_synth:
        payload["force_synth"] = True
    return payload


def _budget_allows_llm() -> bool:
    budget = current_budget()
    return budget is None or budget.can_llm()


def _run[T](coro: Coroutine[Any, Any, T]) -> T:
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(coro)
    result: dict[str, Any] = {}

    def _inner() -> None:
        result["value"] = asyncio.run(coro)

    thread = threading.Thread(target=_inner)
    thread.start()
    thread.join()
    return result["value"]  # type: ignore[no-any-return]


def _collect(
    subq: SubQ,
    queries: list[str],
    search: SearchProvider,
    fetch: FetchFn,
    existing: list[Source],
) -> list[Source]:
    budget = current_budget()
    hits: dict[str, SearchResult] = {}
    docs: dict[str, SourceDoc] = {}
    settings = get_settings()
    connectors = get_connectors(settings)
    # A model's routing choice (including a saved checkpoint) is not permission
    # to access a social account or browser session.
    routed = [
        key for key in (subq.sources or ["web"])
        if key in connectors and key not in SOCIAL_SOURCE_TYPES and key != "youtube"
    ]
    if "web" not in routed:
        routed.append("web")

    query = queries[0] if queries else subq.question
    for key in routed:
        connector = connectors.get(key)
        if connector is None:
            continue
        if budget is not None and not budget.can_search():
            break
        try:
            found = _run(connector.search(query, limit=8))
        except Exception:
            found = []
        for doc in found:
            previous = docs.get(doc.url)
            if previous is None:
                docs[doc.url] = doc

    for item_query in queries[:3]:
        if budget is not None and not budget.can_search():
            break
        try:
            results = search.search(item_query, limit=8)
        except BudgetExceeded:
            break
        except Exception:
            results = []
        for item in results:
            prior = hits.get(item.url)
            if prior is None or item.score > prior.score:
                hits[item.url] = item
            if item.url not in docs:
                docs[item.url] = SourceDoc(
                    source_type="web",
                    external_id=item.url,
                    url=item.url,
                    title=item.title,
                    text=item.snippet,
                    engagement={"domain_score": round(item.score * 10)},
                    raw={"domain": item.domain},
                )

    ranked_docs = sorted(docs.values(), key=combined_score, reverse=True)
    by_id = {source.id: source for source in existing}
    take = 8 if len(by_id) < 6 else 4
    for doc in ranked_docs[:take]:
        if budget is not None and not budget.can_fetch():
            break
        excerpt = doc.text
        title = doc.title
        url = doc.url
        if doc.source_type == "web" or not excerpt:
            try:
                page = fetch(url)
            except BudgetExceeded:
                break
            except Exception:
                page = None
            if page is not None and page.text:
                chunks = chunk_text(page.text)
                top = rank_chunks(subq.question, chunks, k=6)
                excerpt_parts = [chunk.text for chunk in top] or [page.text[:1500]]
                excerpt = "\n\n".join(excerpt_parts)[:2000]
                title = page.title or title
        if not excerpt:
            excerpt = title
        if doc.source_type in SOCIAL_SOURCE_TYPES:
            excerpt = f"[social signal] {excerpt}"[:2000]
        sid = source_id_for(url)
        by_id[sid] = Source(
            id=sid,
            url=url,
            title=title,
            domain=domain_of(url),
            score=combined_score(doc),
            excerpt=excerpt[:2000],
            source_type=doc.source_type,
            engagement=dict(doc.engagement),
        )
    return list(by_id.values())


def _extract(chat: Any, subq: SubQ, sources: list[Source]) -> list[Note]:
    chunks: list[dict[str, str]] = []
    for source in sources:
        ranked = rank_chunks(subq.question, chunk_text(source.excerpt), k=6)
        text = "\n\n".join(chunk.text for chunk in ranked) or source.excerpt
        chunks.append({"source_id": source.id, "url": source.url, "text": text[:2500]})
    prompt = render_prompt("extract_notes.j2", question=subq.question, chunks=chunks)
    try:
        batch = structured(chat, NoteBatch, [HumanMessage(content=prompt)], node="extract_notes")
    except StructuredOutputError:
        return []
    known = {source.id: source for source in sources}
    repaired: list[Note] = []
    for note in batch.notes:
        source_id = note.source_id if note.source_id in known else ""
        if not source_id and note.evidence_quote:
            for source in sources:
                if note.evidence_quote in (source.excerpt or ""):
                    source_id = source.id
                    break
        if not source_id:
            continue
        repaired.append(note.model_copy(update={"source_id": source_id, "subq_id": subq.id}))
    return repaired


def _reflect(chat: Any, subq: SubQ, notes: list[Note]) -> Reflection:
    prompt = render_prompt(
        "reflect.j2",
        question=subq.question,
        notes=[note.model_dump() for note in notes],
    )
    try:
        return structured(chat, Reflection, [HumanMessage(content=prompt)], node="reflect")
    except StructuredOutputError:
        return Reflection(answered=True, follow_up_query=None)
