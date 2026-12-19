"""Browser session proxy, open URL, tasks, and audit log."""

from __future__ import annotations

from typing import Any

import httpx
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from sqlalchemy import select

from kural.browser.agent import run_browser_task
from kural.config import get_settings
from kural.db.models import BrowserAudit
from kural.db.session import session_scope
from kural.jobs.service import create_job, update_job

router = APIRouter(tags=["browser"])


class OpenBody(BaseModel):
    url: str


class TaskBody(BaseModel):
    goal: str
    start_url: str | None = None


@router.get("/browser/sessions")
async def browser_sessions() -> list[dict[str, Any]]:
    settings = get_settings()
    if settings.fake_browser:
        return [
            {"site": "x", "logged_in": False, "account_label": None},
            {"site": "linkedin", "logged_in": False, "account_label": None},
            {"site": "reddit", "logged_in": False, "account_label": None},
            {"site": "github", "logged_in": False, "account_label": None},
        ]
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.get(f"{settings.browser_control_url.rstrip('/')}/sessions")
            response.raise_for_status()
            payload = response.json()
    except Exception as exc:
        raise HTTPException(502, f"browser control unavailable: {exc}") from exc
    return payload if isinstance(payload, list) else []


@router.post("/browser/open")
async def browser_open(body: OpenBody) -> dict[str, Any]:
    settings = get_settings()
    if settings.fake_browser:
        return {"url": body.url, "ok": True}
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                f"{settings.browser_control_url.rstrip('/')}/open", json={"url": body.url}
            )
            response.raise_for_status()
            payload = response.json()
    except Exception as exc:
        raise HTTPException(502, f"browser control unavailable: {exc}") from exc
    return payload if isinstance(payload, dict) else {"url": body.url}


@router.post("/browser/tasks")
async def browser_tasks(body: TaskBody) -> dict[str, str]:
    with session_scope() as session:
        job = create_job(
            session,
            "browser.task",
            {"goal": body.goal, "start_url": body.start_url},
        )
        job_id = job.id
        update_job(session, job_id, status="running", progress=0.1)
    result = await run_browser_task(body.goal, body.start_url)
    with session_scope() as session:
        update_job(session, job_id, status="done", progress=1.0, result=result.model_dump())
    return {"job_id": job_id}


@router.get("/browser/audit")
def browser_audit(limit: int = 100) -> list[dict[str, Any]]:
    with session_scope() as session:
        rows = list(
            session.scalars(select(BrowserAudit).order_by(BrowserAudit.ts.desc()).limit(limit))
        )
        return [
            {
                "id": row.id,
                "site": row.site,
                "action": row.action,
                "url": row.url,
                "ok": row.ok,
                "ms": row.ms,
                "ts": row.ts.isoformat() if row.ts else None,
            }
            for row in rows
        ]
