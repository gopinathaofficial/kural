"""Knowledge base documents, search, and persona."""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from pydantic import BaseModel
from sqlalchemy import select

from kural.api.contracts import KnowledgeDocOut
from kural.db.models import KbChunk, KbDocument, Persona, Project
from kural.db.session import session_scope
from kural.kb.ingest import ingest_bytes, ingest_repo, ingest_url
from kural.kb.persona import DEFAULT_PERSONA, persona_to_dict
from kural.kb.search import kb_search
from kural.studio_links import kb_exclusions, kb_usage, set_kb_exclusion

router = APIRouter(tags=["kb"])


class KbJsonBody(BaseModel):
    url: str | None = None
    repo: str | None = None
    title: str | None = None


class ExclusionBody(BaseModel):
    excluded: bool = True
    project_id: str | None = None


class PersonaBody(BaseModel):
    tone: str | None = None
    audience: str | None = None
    do: list[str] | None = None
    dont: list[str] | None = None
    banned_phrases: list[str] | None = None
    sample_posts: list[str] | None = None
    signature_cta: str | None = None


def _doc_out(session: Any, row: KbDocument, chunks: int = 0) -> dict[str, Any]:
    usage = kb_usage(session, row)
    exclusions = kb_exclusions(row)
    return {
        "id": row.id,
        "kind": row.kind,
        "title": row.title,
        "source": row.source,
        "path": row.path,
        "meta": row.meta,
        "chunks": chunks,
        "created_at": row.created_at.isoformat() if row.created_at else None,
        "ingestion_state": "ready" if chunks > 0 else "incomplete",
        "provenance": {"kind": row.kind, "source": row.source, "path": row.path},
        "usage": usage,
        "usage_count": len(usage),
        "exclusions": exclusions,
    }


@router.get("/kb/documents", response_model=list[KnowledgeDocOut])
def list_documents() -> list[dict[str, Any]]:
    with session_scope() as session:
        docs = list(session.scalars(select(KbDocument).order_by(KbDocument.created_at.desc())))
        out: list[dict[str, Any]] = []
        for doc in docs:
            count = len(list(session.scalars(select(KbChunk).where(KbChunk.doc_id == doc.id))))
            out.append(_doc_out(session, doc, count))
        return out


@router.post("/kb/documents")
async def create_document(
    file: Annotated[UploadFile | None, File()] = None,
    url: Annotated[str | None, Form()] = None,
    repo: Annotated[str | None, Form()] = None,
    title: Annotated[str | None, Form()] = None,
) -> dict[str, Any]:
    with session_scope() as session:
        if file is not None:
            data = await file.read()
            row = await ingest_bytes(session, data, file.filename or "upload.txt", title=title)
        elif url:
            row = await ingest_url(session, url)
        elif repo:
            row = await ingest_repo(session, repo)
        else:
            raise HTTPException(400, "provide a file, url, or repo")
        count = len(list(session.scalars(select(KbChunk).where(KbChunk.doc_id == row.id))))
        return _doc_out(session, row, count)


@router.post("/kb/documents/json")
async def create_document_json(body: KbJsonBody) -> dict[str, Any]:
    with session_scope() as session:
        if body.url:
            row = await ingest_url(session, body.url)
        elif body.repo:
            row = await ingest_repo(session, body.repo)
        else:
            raise HTTPException(400, "provide url or repo")
        count = len(list(session.scalars(select(KbChunk).where(KbChunk.doc_id == row.id))))
        return _doc_out(session, row, count)


@router.get("/kb/documents/{doc_id}", response_model=KnowledgeDocOut)
def get_document(doc_id: str) -> dict[str, Any]:
    with session_scope() as session:
        row = session.get(KbDocument, doc_id)
        if row is None:
            raise HTTPException(404, "document not found")
        count = len(list(session.scalars(select(KbChunk).where(KbChunk.doc_id == row.id))))
        return _doc_out(session, row, count)


@router.post("/kb/documents/{doc_id}/exclusions", response_model=KnowledgeDocOut)
def exclude_document(doc_id: str, body: ExclusionBody) -> dict[str, Any]:
    with session_scope() as session:
        row = session.get(KbDocument, doc_id)
        if row is None:
            raise HTTPException(404, "document not found")
        if body.project_id and session.get(Project, body.project_id) is None:
            raise HTTPException(404, "project not found")
        exclusions = set_kb_exclusion(row, excluded=body.excluded, project_id=body.project_id)
        session.add(row)
        session.flush()
        count = len(list(session.scalars(select(KbChunk).where(KbChunk.doc_id == row.id))))
        payload = _doc_out(session, row, count)
        payload["exclusions"] = exclusions
        return payload


@router.delete("/kb/documents/{doc_id}")
def delete_document(doc_id: str) -> dict[str, Any]:
    with session_scope() as session:
        row = session.get(KbDocument, doc_id)
        if row is None:
            raise HTTPException(404, "document not found")
        usage = kb_usage(session, row)
        for chunk in session.scalars(select(KbChunk).where(KbChunk.doc_id == doc_id)):
            session.delete(chunk)
        session.delete(row)
        return {"status": "deleted", "id": doc_id, "usage": usage}


@router.get("/kb/search")
async def search_kb(q: str, k: int = 6) -> list[dict[str, Any]]:
    with session_scope() as session:
        return await kb_search(q, k=k, session=session)


@router.get("/persona")
def get_persona() -> dict[str, Any]:
    with session_scope() as session:
        row = session.get(Persona, "default")
        if row is None:
            return dict(DEFAULT_PERSONA)
        payload = persona_to_dict(row)
        # Persist plan defaults when S0 seeded empty banned phrases.
        if not row.banned_phrases:
            row.tone = str(payload["tone"])
            row.audience = str(payload["audience"])
            row.banned_phrases = list(payload["banned_phrases"])
            row.signature_cta = str(payload["signature_cta"])
            session.add(row)
        return payload


@router.put("/persona")
def put_persona(body: PersonaBody) -> dict[str, Any]:
    with session_scope() as session:
        row = session.get(Persona, "default")
        if row is None:
            row = Persona(id="default")
            session.add(row)
        if body.tone is not None:
            row.tone = body.tone
        if body.audience is not None:
            row.audience = body.audience
        if body.do is not None:
            row.do = list(body.do)
        if body.dont is not None:
            row.dont = list(body.dont)
        if body.banned_phrases is not None:
            row.banned_phrases = list(body.banned_phrases)
        if body.sample_posts is not None:
            row.sample_posts = list(body.sample_posts)
        if body.signature_cta is not None:
            row.signature_cta = body.signature_cta
        session.flush()
        return persona_to_dict(row)
