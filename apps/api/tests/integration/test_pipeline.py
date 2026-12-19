"""Parent graph with FakeLLM, Postgres checkpointer, and approval gates."""

from __future__ import annotations

import uuid
from pathlib import Path

import pytest
from sqlalchemy.orm import Session

from kural.agents.pipeline import PipelineDeps, execute_run
from kural.checkpoint import checkpointer_for
from kural.config import get_settings
from kural.db.models import Run
from kural.llm.defaults import default_fake_llm
from kural.render.client import RenderResult
from kural.tools.fetch import FetchResult
from kural.tools.search import SearchResult
from tests.unit.test_research import FIXTURE, FakeSearch


class FakeRenderer:
    def render(self, job_id: str, doc: dict) -> RenderResult:
        return RenderResult(
            job_id=job_id,
            status="done",
            progress=1.0,
            mp4_path=f"jobs/{job_id}/reel.mp4",
            thumb_path=f"jobs/{job_id}/thumb.png",
        )


def _fetch(url: str) -> FetchResult:
    text = Path(FIXTURE).read_text(encoding="utf-8")
    return FetchResult(url=url, title="Hash map collisions", text=text)


def _qa_ok(*_args: object, **_kwargs: object) -> dict:
    return {"passed": True, "checks": [{"name": "stub", "passed": True, "detail": "ok"}]}


def _deps(session: Session, saver: object, auto: bool) -> PipelineDeps:
    settings = get_settings()
    llm = default_fake_llm()
    return PipelineDeps(
        settings=settings.model_copy(
            update={"auto_approve": auto, "publish_dry_run": True, "fake_llm": True}
        ),
        session=session,
        checkpointer=saver,
        chat=llm,
        reasoner=llm,
        renderer=FakeRenderer(),
        search_provider=FakeSearch(),
        fetch=_fetch,
        qa_fn=_qa_ok,
    )


def _insert_run(session: Session, *, auto: bool) -> str:
    run_id = uuid.uuid4().hex[:12]
    session.add(
        Run(
            id=run_id,
            topic="hash map collisions",
            brief={
                "topic": "hash map collisions",
                "audience": "intermediate",
                "angle": "mental model",
                "target_seconds": 45,
                "auto_approve": auto,
            },
            status="queued",
            thread_id=run_id,
            auto_approve=auto,
        )
    )
    session.commit()
    return run_id


@pytest.mark.db
def test_pipeline_pauses_at_script_approval_and_resume_continues(
    db_session: Session, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("KURAL_FAKE_LLM", "1")
    monkeypatch.setenv("PUBLISH_DRY_RUN", "true")
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    get_settings.cache_clear()
    run_id = _insert_run(db_session, auto=False)
    with checkpointer_for() as saver:
        deps = _deps(db_session, saver, auto=False)
        execute_run(run_id, session=db_session, checkpointer=saver, deps=deps)
        db_session.expire_all()
        run = db_session.get(Run, run_id)
        assert run is not None
        assert run.status == "awaiting_script_approval"

        execute_run(
            run_id,
            session=db_session,
            checkpointer=saver,
            deps=deps,
            resume={"action": "approve"},
        )
        db_session.expire_all()
        run = db_session.get(Run, run_id)
        assert run is not None
        assert run.status == "awaiting_publish_approval"

        execute_run(
            run_id,
            session=db_session,
            checkpointer=saver,
            deps=deps,
            resume={"action": "approve"},
        )
        db_session.expire_all()
        run = db_session.get(Run, run_id)
        assert run is not None
        assert run.status == "done"


@pytest.mark.db
def test_auto_approve_dry_run_reaches_done(
    db_session: Session, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("KURAL_FAKE_LLM", "1")
    monkeypatch.setenv("AUTO_APPROVE", "true")
    monkeypatch.setenv("PUBLISH_DRY_RUN", "true")
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    get_settings.cache_clear()
    run_id = _insert_run(db_session, auto=True)
    with checkpointer_for() as saver:
        deps = _deps(db_session, saver, auto=True)
        execute_run(run_id, session=db_session, checkpointer=saver, deps=deps)
    db_session.expire_all()
    run = db_session.get(Run, run_id)
    assert run is not None
    assert run.status == "done"
    from kural.db.repo import posts_for_run

    posts = posts_for_run(db_session, run_id)
    assert len(posts) == 2
    assert all("dry_run" in post.status for post in posts)


# Imported for type checkers that scan unused SearchResult in FakeSearch path.
_ = SearchResult
