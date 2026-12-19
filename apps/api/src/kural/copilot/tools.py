"""Typed copilot tools wrapping studio services. Never raw HTTP."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session
from ulid import ULID

from kural.calendar.service import schedule, suggest_slots
from kural.db.models import Asset, Idea, Media, Project
from kural.inbox.draft import draft_reply
from kural.publish.dry_run import DryRunPublisher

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
                    "status": "ready",
                    "title": fmt,
                }
                memory.assets.append(asset)
                assets.append(asset)
        else:
            for item in existing:
                item["status"] = "ready"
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


def render_asset(asset_id: str, memory: MemoryStudio | None = None) -> dict[str, Any]:
    result = {"asset_id": asset_id, "status": "queued"}
    if memory is not None:
        memory.calls.append(("render_asset", {"asset_id": asset_id}))
    return result


def schedule_asset(
    session: Session | None,
    asset_id: str,
    platform: str,
    format: str,
    at_iso: str,
    memory: MemoryStudio | None = None,
) -> dict[str, Any]:
    payload = {
        "asset_id": asset_id,
        "platform": platform,
        "format": format,
        "at": at_iso,
        "status": "scheduled",
    }
    if memory is not None:
        memory.calls.append(("schedule_asset", payload))
        memory.posts.append(payload)
        return payload
    if session is None:
        return payload
    row = schedule(session, asset_id, platform, format, datetime.fromisoformat(at_iso))
    payload["id"] = row.id
    return payload


def suggest_slots_tool(
    session: Session | None, platform: str, memory: MemoryStudio | None = None
) -> list[str]:
    del memory
    slots = suggest_slots(session, platform)
    return [slot.isoformat() for slot in slots[:8]]


async def publish_dry_run(
    session: Session | None, post_id: str, memory: MemoryStudio | None = None
) -> dict[str, Any]:
    publisher = DryRunPublisher("instagram")
    from kural.publish.base import PublishRequest

    req = PublishRequest(
        platform="instagram",
        format="image",
        files=[],
        caption={"caption": "dry"},
        idempotency_key=post_id,
    )
    result = await publisher.publish(req)
    payload = {"post_id": post_id, "status": result.status, "external_id": result.external_id}
    if memory is not None:
        memory.calls.append(("publish_dry_run", {"post_id": post_id}))
    del session
    return payload


def search_media(
    session: Session | None, q: str, memory: MemoryStudio | None = None
) -> list[dict[str, Any]]:
    if memory is not None:
        return [item for item in memory.media if q.lower() in str(item.get("filename", "")).lower()]
    if session is None:
        return []
    rows = session.scalars(select(Media).where(Media.filename.ilike(f"%{q}%")).limit(20)).all()
    return [{"id": row.id, "filename": row.filename, "kind": row.kind} for row in rows]


def kb_search(session: Session | None, q: str) -> list[dict[str, Any]]:
    if session is None:
        return []
    from kural.db.models import KbChunk

    hits = []
    for chunk in session.scalars(select(KbChunk).limit(40)):
        if q.lower() in chunk.text.lower():
            hits.append({"id": chunk.id, "text": chunk.text[:240]})
        if len(hits) >= 5:
            break
    return hits


def get_analytics_overview(session: Session | None, range: str = "28d") -> dict[str, Any]:
    del session
    return {"range": range, "views": 0, "reach": 0, "posts": 0}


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
        return create_project(
            session,
            str(args.get("title") or "Untitled"),
            args.get("pillar"),
            list(args.get("formats") or []),
            args.get("source"),
            memory,
        )
    if name == "run_research":
        return run_research(str(args.get("topic") or ""), memory)
    if name == "generate_pack":
        return generate_pack(
            session, str(args.get("project_id") or ""), list(args.get("formats") or []), memory
        )
    if name == "list_assets":
        return list_assets(session, str(args.get("project_id") or ""), memory)
    if name == "render_asset":
        return render_asset(str(args.get("asset_id") or ""), memory)
    if name == "schedule_asset":
        return schedule_asset(
            session,
            str(args.get("asset_id") or ""),
            str(args.get("platform") or "instagram"),
            str(args.get("format") or "carousel"),
            str(args.get("at_iso") or ""),
            memory,
        )
    if name == "suggest_slots":
        return suggest_slots_tool(session, str(args.get("platform") or "instagram"), memory)
    if name == "publish_dry_run":
        return await publish_dry_run(session, str(args.get("post_id") or ""), memory)
    if name == "search_media":
        return search_media(session, str(args.get("q") or ""), memory)
    if name == "kb_search":
        return kb_search(session, str(args.get("q") or ""))
    if name == "get_analytics_overview":
        return get_analytics_overview(session, str(args.get("range") or "28d"))
    if name == "draft_reply":
        return draft_reply_tool(session, str(args.get("comment_id") or ""), memory)
    raise RuntimeError(f"unknown tool {name}")
