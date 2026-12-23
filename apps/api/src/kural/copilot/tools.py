"""Typed copilot tools wrapping studio services. Never raw HTTP."""

from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session
from ulid import ULID

from kural.calendar.service import suggest_slots
from kural.db.models import Asset, Idea, Media, Project
from kural.inbox.draft import draft_reply

TOOL_NAMES = [
    "search_ideas",
    "create_project",
    "run_research",
    "generate_pack",
    "list_assets",
    "render_asset",
    "schedule_asset",
    "suggest_slots",
    "publish_dry_run",
    "search_media",
    "kb_search",
    "get_analytics_overview",
    "draft_reply",
    "search_traces",
    "get_trace",
]


class MemoryStudio:
    """In-memory stand-in used when workstream tables or a DB session are absent."""

    def __init__(self) -> None:
        self.ideas: list[dict[str, Any]] = []
        self.projects: list[dict[str, Any]] = []
        self.assets: list[dict[str, Any]] = []
        self.posts: list[dict[str, Any]] = []
        self.media: list[dict[str, Any]] = []
        self.calls: list[tuple[str, dict[str, Any]]] = []


def search_ideas(
    session: Session | None, q: str, memory: MemoryStudio | None = None
) -> list[dict[str, Any]]:
    if session is None:
        store = memory or MemoryStudio()
        return [item for item in store.ideas if q.lower() in str(item.get("title", "")).lower()]
    rows = session.scalars(select(Idea).where(Idea.title.ilike(f"%{q}%")).limit(20)).all()
    return [
        {"id": row.id, "title": row.title, "status": row.status, "kind": row.kind} for row in rows
    ]


def create_project(
    session: Session | None,
    title: str,
    pillar: str | None = None,
    formats: list[str] | None = None,
    source: str | None = None,
    memory: MemoryStudio | None = None,
) -> dict[str, Any]:
    payload = {
        "id": str(ULID()),
        "title": title,
        "pillar": pillar,
        "formats": formats or [],
        "source": source,
        "status": "draft",
    }
    if memory is not None:
        memory.calls.append(("create_project", payload))
        memory.projects.append(payload)
        for fmt in list(payload.get("formats") or []):
            asset = {
                "id": str(ULID()),
                "project_id": payload["id"],
                "kind": fmt if fmt != "carousel" else "carousel",
                "status": "draft",
                "title": title,
            }
            memory.assets.append(asset)
        return payload
    if session is None:
        return payload
    project = Project(
        id=payload["id"],
        title=title,
        pillar=pillar,
        status="draft",
        brief={"formats": formats or [], "source": source},
    )
    session.add(project)
    session.flush()
    return payload


def run_research(topic: str, memory: MemoryStudio | None = None) -> dict[str, Any]:
    result = {"topic": topic, "status": "queued", "run_id": str(ULID())}
    if memory is not None:
        memory.calls.append(("run_research", {"topic": topic}))
    return result


def generate_pack(
    session: Session | None,
    project_id: str,
    formats: list[str] | None = None,
    memory: MemoryStudio | None = None,
) -> dict[str, Any]:
    assets = []
    wanted = formats or ["carousel"]
    if memory is not None:
        memory.calls.append(("generate_pack", {"project_id": project_id, "formats": wanted}))
        existing = [item for item in memory.assets if item["project_id"] == project_id]
        if not existing:
            for fmt in wanted:
                asset = {
                    "id": str(ULID()),
                    "project_id": project_id,
                    "kind": fmt,
                    "status": "draft",
                    "title": fmt,
                }
                memory.assets.append(asset)
                assets.append(asset)
        else:
            for item in existing:
                item["status"] = "draft"
                assets.append(item)
        return {"project_id": project_id, "assets": assets}
    if session is None:
        return {"project_id": project_id, "assets": []}
    rows = session.scalars(select(Asset).where(Asset.project_id == project_id)).all()
    return {
        "project_id": project_id,
        "assets": [{"id": row.id, "kind": row.kind, "status": row.status} for row in rows],
    }


def list_assets(
    session: Session | None, project_id: str, memory: MemoryStudio | None = None
) -> list[dict[str, Any]]:
    if memory is not None:
        return [item for item in memory.assets if item["project_id"] == project_id]
    if session is None:
        return []
    rows = session.scalars(select(Asset).where(Asset.project_id == project_id)).all()
    return [
        {"id": row.id, "kind": row.kind, "status": row.status, "title": row.title} for row in rows
    ]


def suggest_slots_tool(
    session: Session | None, platform: str, memory: MemoryStudio | None = None
) -> list[str]:
    del memory
    slots = suggest_slots(session, platform)
    return [slot.isoformat() for slot in slots[:8]]


def search_media(
    session: Session | None, q: str, memory: MemoryStudio | None = None
) -> list[dict[str, Any]]:
    if memory is not None:
        return [item for item in memory.media if q.lower() in str(item.get("filename", "")).lower()]
    if session is None:
        return []
    rows = session.scalars(select(Media).where(Media.filename.ilike(f"%{q}%")).limit(20)).all()
    return [{"id": row.id, "filename": row.filename, "kind": row.kind} for row in rows]


async def kb_search(session: Session | None, q: str) -> list[dict[str, Any]]:
    if session is None:
        return []
    from kural.kb.search import kb_search as search

    hits = await search(q, 5, session=session)
    return [{"id": hit["id"], "title": hit["title"], "source": hit["source"],
             "text": hit["text"][:600]} for hit in hits]


def get_analytics_overview(session: Session | None, range: str = "28d") -> dict[str, Any]:
    if session is None:
        return {"range": range, "views": 0, "reach": 0, "posts": 0, "missing": True}
    from kural.api.routes_analytics import overview

    payload = overview(range)
    totals = payload.get("totals") or {}
    return {
        "range": range,
        "views": totals.get("views"),
        "reach": totals.get("reach"),
        "posts": totals.get("posts"),
        "missing": not totals.get("posts"),
    }


def draft_reply_tool(
    session: Session | None, comment_id: str, memory: MemoryStudio | None = None
) -> dict[str, Any]:
    if memory is not None:
        memory.calls.append(("draft_reply", {"comment_id": comment_id}))
        return {"comment_id": comment_id, "text": "Thanks for the note.", "kind": "praise"}
    if session is None:
        return {"comment_id": comment_id, "text": "", "kind": "praise"}
    from kural.db.models import Comment

    comment = session.get(Comment, comment_id)
    if comment is None:
        raise RuntimeError("comment not found")
    draft = draft_reply(session, comment)
    return {"comment_id": comment_id, "text": draft.text, "kind": draft.kind}


async def dispatch(
    name: str,
    args: dict[str, Any],
    session: Session | None = None,
    memory: MemoryStudio | None = None,
) -> Any:
    if name == "search_ideas":
        return search_ideas(session, str(args.get("q") or ""), memory)
    if name == "create_project":
        if session is not None:
            from kural.api.project_creation import ProjectBody, SourceIn, submit_project

            title = str(args.get("title") or "Untitled")
            formats = list(args.get("formats") or [])
            created = await submit_project(
                ProjectBody(
                    title=title,
                    pillar=args.get("pillar"),
                    formats=formats or None,
                    source=SourceIn(kind="topic", value=str(args.get("source") or title)),
                    auto_pack=bool(formats),
                ),
                str(args.get("idempotency_key") or "") or None,
            )
            return {"id": created["project_id"], **created, "status": "researching"}
        return create_project(
            session,
            str(args.get("title") or "Untitled"),
            args.get("pillar"),
            list(args.get("formats") or []),
            args.get("source"),
            memory,
        )
    if name == "run_research":
        if session is not None:
            return {"status": "review_required", "message": "Open the project research run."}
        return run_research(str(args.get("topic") or ""), memory)
    if name == "generate_pack":
        if session is not None:
            return {
                "status": "queued_after_research",
                "project_id": str(args.get("project_id") or ""),
                "message": "Drafts start only after a valid research report commits.",
            }
        return generate_pack(
            session, str(args.get("project_id") or ""), list(args.get("formats") or []), memory
        )
    if name == "list_assets":
        return list_assets(session, str(args.get("project_id") or ""), memory)
    if name in {"render_asset", "schedule_asset", "publish_dry_run"}:
        return {"status": "review_required", "message": "Review the draft in Studio first."}
    if name == "suggest_slots":
        return suggest_slots_tool(session, str(args.get("platform") or "instagram"), memory)
    if name == "search_media":
        return search_media(session, str(args.get("q") or ""), memory)
    if name == "kb_search":
        return await kb_search(session, str(args.get("q") or ""))
    if name == "get_analytics_overview":
        return get_analytics_overview(session, str(args.get("range") or "28d"))
    if name == "draft_reply":
        return draft_reply_tool(session, str(args.get("comment_id") or ""), memory)
    if name in {"search_traces", "get_trace"}:
        from kural.telemetry import query

        if session is None:
            return []
        if name == "get_trace":
            return query.summarize(query.get_trace(session, str(args.get("trace_id") or "")))
        return query.search_traces(session, str(args.get("q") or ""),
                                   status="error" if args.get("failed_only") else "", limit=10)
    raise RuntimeError(f"unknown tool {name}")
