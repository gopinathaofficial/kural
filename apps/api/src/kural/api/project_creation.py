"""One creation transaction for the wizard and idea shortcut."""

from __future__ import annotations

import hashlib
import json
import uuid
from typing import Annotated, Literal

from fastapi import Header, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from ulid import ULID

from kural.assets.schema import selected_formats
from kural.db.models import Idea, Project, Run
from kural.db.session import session_scope
from kural.events import publish_event
from kural.jobs.service import create_job
from kural.queue import notify_work

CreationKey = Annotated[
    str | None, Header(alias="Idempotency-Key", min_length=1, max_length=128, pattern=r"^\S+$")
]


class SourceIn(BaseModel):
    kind: Literal["topic", "url", "repo", "media"]
    value: str


class ProjectBody(BaseModel):
    formats: list[str] | None = None
    auto_pack: bool = True
    title: str = ""
    pillar: str | None = None
    idea_id: str | None = None
    source: SourceIn | None = None
    target_seconds: int | None = 45
    audience: str = "intermediate"
    angle: str = "mental model"


class CreateProjectBody(ProjectBody):
    title: str
    source: SourceIn


def _replay(key: str, fingerprint: str) -> dict[str, str] | None:
    with session_scope() as session:
        existing = session.scalar(select(Run).where(Run.creation_key == key))
        if existing is None:
            return None
        if existing.creation_hash != fingerprint:
            raise HTTPException(409, "Idempotency-Key is already bound to a different request.")
        if not existing.project_id or not existing.research_job_id:
            raise HTTPException(409, "Existing creation is incomplete. Inspect the original run.")
        return {"project_id": existing.project_id, "run_id": existing.id,
                "job_id": existing.research_job_id}


async def submit_project(body: ProjectBody, key: str | None) -> dict[str, str]:
    fingerprint = hashlib.sha256(json.dumps(body.model_dump(), sort_keys=True).encode()).hexdigest()
    if key and (prior := _replay(key, fingerprint)):
        return prior
    try:
        formats = selected_formats(body.formats or []) if body.formats or body.auto_pack else []
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc

    project_id, run_id = str(ULID()), uuid.uuid4().hex[:12]
    try:
        with session_scope() as session:
            idea = session.get(Idea, body.idea_id) if body.idea_id else None
            if body.idea_id is not None and idea is None:
                raise HTTPException(404, "idea not found")
            topic = body.title.strip() or (idea.title if idea else "")
            if not topic and body.source:
                topic = body.source.value.strip()
            if not topic:
                raise HTTPException(422, "A project needs a topic.")
            pillar = body.pillar or (idea.pillar if idea else None)
            brief = {
                "topic": topic, "audience": body.audience, "angle": body.angle,
                "target_seconds": body.target_seconds or 45, "pillar": pillar,
                "source": (
                    body.source.model_dump()
                    if body.source
                    else {"kind": "topic", "value": topic}
                ),
                "formats": formats, "auto_pack": body.auto_pack,
            }
            session.add(Project(id=project_id, title=topic, pillar=pillar, idea_id=body.idea_id,
                                status="researching", brief=brief))
            session.flush()  # The existing runs.project_id foreign key is enforced by Postgres.
            run = Run(id=run_id, topic=topic, brief=brief, status="queued", thread_id=run_id,
                      auto_approve=False, project_id=project_id, creation_key=key,
                      creation_hash=fingerprint if key else None)
            session.add(run)
            # The unique constraint is the arbiter even across independent API processes.
            session.flush()
            job = create_job(session, "run.research", {"project_id": project_id, "run_id": run_id})
            run.research_job_id = job.id
            if idea:
                idea.status = "researching"
            job_id = job.id
    except IntegrityError:
        # The losing transaction has rolled back completely, including its project.
        if key and (prior := _replay(key, fingerprint)):
            return prior
        raise
    publish_event(run_id, type="status", node="intake", message="Research queued", status="queued")
    await notify_work(run_id, "run_pipeline", run_id)
    return {"project_id": project_id, "run_id": run_id, "job_id": job_id}
