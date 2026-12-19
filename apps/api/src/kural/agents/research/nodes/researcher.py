"""Researcher node: search, fetch, rank, extract notes, reflect. Fan-out target."""

from __future__ import annotations

import hashlib
import threading
from collections.abc import Callable
from typing import Any

from langchain_core.messages import HumanMessage

from kural.agents.research.prompts import render_prompt
from kural.agents.research.state import Note, NoteBatch, Reflection, Source, SubQ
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
            found = _collect(subq.question, queries, search, fetch, sources)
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


def _collect(
    question: str,
    queries: list[str],
    search: SearchProvider,
    fetch: FetchFn,
    existing: list[Source],
) -> list[Source]:
    budget = current_budget()
    hits: dict[str, SearchResult] = {}
    for query in queries[:3]:
        if budget is not None and not budget.can_search():
            break
        try:
            results = search.search(query, limit=8)
        except BudgetExceeded:
            break
        for item in results:
            previous = hits.get(item.url)
            if previous is None or item.score > previous.score:
                hits[item.url] = item
    by_id = {source.id: source for source in existing}
    # Fetch more than the first four when unique sources are still thin.
    # The e2e bar is six distinct sources, and some pages extract empty.
    take = 8 if len(by_id) < 6 else 4
    ranked = sorted(hits.values(), key=lambda row: row.score, reverse=True)[:take]
    for item in ranked:
        if budget is not None and not budget.can_fetch():
            break
        try:
            page = fetch(item.url)
        except BudgetExceeded:
            break
        if not page.text:
            continue
        chunks = chunk_text(page.text)
        top = rank_chunks(question, chunks, k=6)
        excerpt_parts = [chunk.text for chunk in top] or [page.text[:1500]]
        excerpt = "\n\n".join(excerpt_parts)[:2000]
        sid = source_id_for(item.url)
        by_id[sid] = Source(
            id=sid,
            url=item.url,
            title=page.title or item.title,
            domain=item.domain or domain_of(item.url),
            score=item.score,
            excerpt=excerpt,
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
    known = {source.id for source in sources}
    repaired: list[Note] = []
    for note in batch.notes:
        source_id = note.source_id if note.source_id in known else sources[0].id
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
