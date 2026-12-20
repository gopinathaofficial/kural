"""Asset pack graph: context, writers, critic, originality, alt text, save."""

from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session
from ulid import ULID

from kural.agents.pack.fakes import pack_fake_llm
from kural.agents.pack.nodes.alt_text import make_alt_text
from kural.agents.pack.nodes.context import make_context
from kural.agents.pack.nodes.critic import make_critic
from kural.agents.pack.nodes.originality import originality_node
from kural.agents.pack.nodes.writers import make_writer
from kural.agents.pack.state import PackState
from kural.assets.schema import PACK_FORMATS, parse_asset_doc, selected_formats
from kural.assets.validate.platform import validate
from kural.config import get_settings
from kural.db.models import Asset, AssetVersion
from kural.llm.runtime import llm_pair


def run_pack(
    project_id: str,
    formats: list[str] | None = None,
    session: Session | None = None,
    *,
    chat: Any | None = None,
    reasoner: Any | None = None,
    report: dict[str, Any] | None = None,
    brief: dict[str, Any] | None = None,
    persist: bool = True,
    source_run_id: str | None = None,
) -> dict[str, Any]:
    """Generate every requested format and optionally save asset versions."""
    wanted = selected_formats(formats if formats is not None else list(PACK_FORMATS))
    chat_llm, reasoner_llm = _llms(chat, reasoner)
    state: PackState = {
        "project_id": project_id,
        "formats": wanted,
        "drafts": {},
        "attempts": {},
        "critiques": {},
        "rewrite": [],
        "report": report or {},
        "brief": brief or {},
    }
    _apply(state, make_context(session)(state))
    _write_all(state, chat_llm, reasoner_llm)
    for _ in range(2):
        critique = make_critic(reasoner_llm)(state)
        _apply(state, critique)
        if not state.get("rewrite"):
            break
        _write_all(state, chat_llm, reasoner_llm)
    orig = originality_node(state)
    _apply(state, orig)
    if state.get("rewrite"):
        _write_all(state, chat_llm, reasoner_llm)
        _apply(state, originality_node(state))
    _apply(state, make_alt_text(chat_llm)(state))
    drafts = dict(state.get("drafts") or {})
    if set(drafts) != set(wanted):
        raise RuntimeError("Generated drafts do not match the requested formats.")
    saved: dict[str, Any] = {}
    if persist and session is not None:
        saved = save_asset_versions(
            session, project_id, drafts, dict(state.get("critiques") or {}), source_run_id
        )
    return {
        "project_id": project_id,
        "drafts": drafts,
        "critiques": state.get("critiques") or {},
        "attempts": state.get("attempts") or {},
        "originality": state.get("originality_flags") or {},
        "assets": saved,
    }


def _apply(state: PackState, update: dict[str, Any]) -> None:
    for key, value in update.items():
        state[key] = value  # type: ignore[literal-required]


def _write_all(state: PackState, chat: Any, reasoner: Any) -> None:
    for kind in state["formats"]:
        update = make_writer(kind, chat, reasoner)(state)
        if not update:
            continue
        drafts = dict(state.get("drafts") or {})
        drafts.update(update.get("drafts") or {})
        state["drafts"] = drafts
        attempts = dict(state.get("attempts") or {})
        attempts.update(update.get("attempts") or {})
        state["attempts"] = attempts
    state["rewrite"] = []


def _llms(chat: Any | None, reasoner: Any | None) -> tuple[Any, Any]:
    if chat is not None and reasoner is not None:
        return chat, reasoner
    settings = get_settings()
    if settings.fake_llm:
        fake = pack_fake_llm()
        return fake, fake
    pair = llm_pair(settings)
    return chat or pair[0], reasoner or pair[1]


def save_asset_versions(
    session: Session,
    project_id: str,
    drafts: dict[str, Any],
    critiques: dict[str, Any],
    source_run_id: str | None = None,
) -> dict[str, Any]:
    saved: dict[str, Any] = {}
    for kind, doc in drafts.items():
        payload = doc if isinstance(doc, dict) else {}
        try:
            parsed = parse_asset_doc(kind, payload)
            payload = parsed.model_dump()
        except Exception:
            pass
        violations = validate(kind, payload)
        asset = session.scalars(
            select(Asset).where(Asset.project_id == project_id, Asset.kind == kind)
            .with_for_update()
        ).first()
        if asset is None:
            asset = Asset(
                id=str(ULID()),
                project_id=project_id,
                kind=kind,
                status="draft",
                current_version=1,
                title=_title_for(kind, payload),
            )
            session.add(asset)
            session.flush()
            version_no = 1
        else:
            version_no = int(asset.current_version or 1) + 1
            asset.current_version = version_no
            asset.status = "draft"
            asset.title = _title_for(kind, payload)
            session.add(asset)
        parent = session.scalars(
            select(AssetVersion).where(
                AssetVersion.asset_id == asset.id, AssetVersion.version == version_no - 1
            )
        ).first()
        version = AssetVersion(
            id=str(ULID()),
            asset_id=asset.id,
            version=version_no,
            doc=payload,
            files=[],
            critic=critiques.get(kind) if isinstance(critiques.get(kind), dict) else None,
            validation={"violations": [item.model_dump() for item in violations]},
            created_by="agent",
            source_run_id=source_run_id,
            parent_version_id=parent.id if parent is not None else None,
            approved=False,
        )
        session.add(version)
        saved[kind] = {"asset_id": asset.id, "version": version_no}
    session.flush()
    return saved


def _title_for(kind: str, doc: dict[str, Any]) -> str:
    if kind == "reel":
        reel_raw = doc.get("reel")
        reel = reel_raw if isinstance(reel_raw, dict) else {}
        meta_raw = reel.get("meta")
        meta = meta_raw if isinstance(meta_raw, dict) else {}
        return str(meta.get("title") or "Reel")
    if kind == "carousel":
        slides_raw = doc.get("slides")
        slides = slides_raw if isinstance(slides_raw, list) else []
        if slides and isinstance(slides[0], dict):
            return str(slides[0].get("title") or "Carousel")
    if kind in {"blog", "yt_long", "linkedin_doc"}:
        return str(doc.get("title") or kind)
    if kind == "linkedin":
        return str(doc.get("hook_line") or "LinkedIn post")
    if kind == "thread":
        posts_raw = doc.get("posts")
        posts = posts_raw if isinstance(posts_raw, list) else []
        if posts and isinstance(posts[0], dict):
            return str(posts[0].get("text") or "Thread")[:70]
    if kind == "image_post":
        slide_raw = doc.get("slide")
        slide = slide_raw if isinstance(slide_raw, dict) else {}
        return str(slide.get("title") or "Image post")
    if kind == "thumbnail":
        return "Thumbnails"
    return kind
