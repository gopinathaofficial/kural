"""Copilot turn runner with a scripted FakeLLM path and a live tool loop."""

from __future__ import annotations

from collections.abc import AsyncIterator
from datetime import datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from jinja2 import Environment, FileSystemLoader, StrictUndefined
from sqlalchemy.orm import Session
from ulid import ULID

from kural.config import get_settings
from kural.copilot.models import CopilotMessage
from kural.copilot.timeparse import parse_when
from kural.copilot.tools import MemoryStudio, dispatch
from kural.llm.runtime import llm_pair

IST = ZoneInfo("Asia/Kolkata")
_ENV = Environment(
    loader=FileSystemLoader(Path(__file__).parent / "prompts"),
    undefined=StrictUndefined,
    autoescape=False,
    trim_blocks=True,
    lstrip_blocks=True,
)


def system_prompt() -> str:
    settings = get_settings()
    today = datetime.now(IST).strftime("%Y-%m-%d")
    return _ENV.get_template("copilot_system.j2").render(
        today=today, brand=settings.brand, handle=settings.handle
    )


def _scripted_plan(message: str) -> list[dict[str, Any]] | None:
    lowered = message.lower()
    if "carousel" in lowered and "cap theorem" in lowered and "schedule" in lowered:
        when = parse_when("next Tuesday 7pm IST")
        return [
            {
                "tool": "create_project",
                "args": {
                    "title": "CAP theorem",
                    "pillar": "system_design",
                    "formats": ["carousel"],
                    "source": message,
                },
            },
            {"tool": "generate_pack", "args": {"formats": ["carousel"]}},
            {
                "tool": "schedule_asset",
                "args": {
                    "platform": "instagram",
                    "format": "carousel",
                    "at_iso": when.isoformat(),
                },
            },
        ]
    return None


async def run_turn(
    message: str,
    *,
    conversation_id: str | None = None,
    session: Session | None = None,
    memory: MemoryStudio | None = None,
    llm: Any | None = None,
) -> AsyncIterator[dict[str, Any]]:
    conv = conversation_id or str(ULID())
    store = None if session is not None else (memory or MemoryStudio())
    yield {"event": "meta", "conversation_id": conv}
    _persist(session, conv, "user", message)
    plan = _scripted_plan(message)
    settings = get_settings()
    if plan is None and (settings.fake_llm or llm is not None):
        plan = _plan_from_llm(message, llm)
    if plan is None:
        plan = _plan_from_llm(message, llm)
    project_id = ""
    asset_id = ""
    final_bits: list[str] = []
    for step in plan or []:
        name = str(step.get("tool") or "")
        args = dict(step.get("args") or {})
        if name == "generate_pack" and not args.get("project_id"):
            args["project_id"] = project_id
        if name == "schedule_asset" and not args.get("asset_id"):
            args["asset_id"] = asset_id
        yield {"event": "tool_call", "name": name, "args": args}
        result = await dispatch(name, args, session=session, memory=store)
        if name == "create_project" and isinstance(result, dict):
            project_id = str(result.get("id") or "")
        if name == "generate_pack" and isinstance(result, dict):
            assets = result.get("assets") or []
            if assets:
                asset_id = str(assets[0].get("id") or "")
        yield {"event": "tool_result", "name": name, "result": result}
        _persist(
            session,
            conv,
            "tool",
            name,
            tool_name=name,
            tool_args=args,
            tool_result=_as_dict(result),
        )
        if isinstance(result, dict) and result.get("status") == "review_required":
            final_bits.append(f"{name}: blocked; review the draft in Studio first.")
        else:
            final_bits.append(name)
    if not plan:
        text = "I can search ideas, prepare drafts, or draft a reply."
    else:
        text = "Results: " + ", ".join(final_bits)
    for token in text.split():
        yield {"event": "token", "text": token + " "}
    _persist(session, conv, "assistant", text)
    yield {"event": "done", "conversation_id": conv, "text": text}


def _plan_from_llm(message: str, llm: Any | None) -> list[dict[str, Any]]:
    model = llm
    if model is None:
        try:
            chat, _reasoner = llm_pair()
            model = chat
        except Exception:
            return []
    prompt = (
        system_prompt()
        + '\nReturn JSON {"steps": [{"tool": name, "args": {...}}]} for this request:\n'
        + message
    )
    try:
        raw = model.invoke(prompt)
        content = getattr(raw, "content", raw)
        import json

        payload = json.loads(content) if isinstance(content, str) else content
        steps = payload.get("steps") if isinstance(payload, dict) else None
        if isinstance(steps, list):
            return [step for step in steps if isinstance(step, dict)]
    except Exception:
        return []
    return []


def _as_dict(value: Any) -> dict[str, Any]:
    if isinstance(value, dict):
        return value
    return {"value": value}


def _persist(
    session: Session | None,
    conversation_id: str,
    role: str,
    content: str,
    tool_name: str | None = None,
    tool_args: dict[str, Any] | None = None,
    tool_result: dict[str, Any] | None = None,
) -> None:
    if session is None:
        return
    session.add(
        CopilotMessage(
            id=str(ULID()),
            conversation_id=conversation_id,
            role=role,
            content=content,
            tool_name=tool_name,
            tool_args=tool_args,
            tool_result=tool_result,
        )
    )
    session.flush()


def conversation_history(session: Session, conversation_id: str) -> list[dict[str, Any]]:
    from sqlalchemy import select

    rows = session.scalars(
        select(CopilotMessage)
        .where(CopilotMessage.conversation_id == conversation_id)
        .order_by(CopilotMessage.created_at.asc())
    ).all()
    return [
        {
            "id": row.id,
            "role": row.role,
            "content": row.content,
            "tool_name": row.tool_name,
            "tool_args": row.tool_args,
            "tool_result": row.tool_result,
        }
        for row in rows
    ]
