"""Shared fixtures. DB tests skip when compose Postgres is unreachable."""

from __future__ import annotations

import os
from collections.abc import Iterator

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session, sessionmaker

CANDIDATE_URLS = [
    os.environ.get("KURAL_TEST_DATABASE_URL"),
    os.environ.get("DATABASE_URL"),
    "postgresql+psycopg://kural:kural@127.0.0.1:5432/kural",
    "postgresql+psycopg://kural:kural@postgres:5432/kural",
]


def postgres_url() -> str | None:
    for url in CANDIDATE_URLS:
        if not url or not url.startswith("postgresql"):
            continue
        try:
            engine = create_engine(url, pool_pre_ping=True)
            with engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            engine.dispose()
            return url
        except Exception:
            continue
    return None


@pytest.fixture(scope="session")
def db_url() -> str:
    url = postgres_url()
    if url is None:
        pytest.skip("compose Postgres is unreachable")
    return url


@pytest.fixture
def db_session(db_url: str, monkeypatch: pytest.MonkeyPatch) -> Iterator[Session]:
    monkeypatch.setenv("DATABASE_URL", db_url)
    monkeypatch.setenv(
        "REDIS_URL", os.environ.get("KURAL_TEST_REDIS_URL", "redis://127.0.0.1:6379/0")
    )
    monkeypatch.setenv("KURAL_FAKE_LLM", "1")
    from kural.config import get_settings
    from kural.db.session import reset_engine
    from kural.events import redis_client

    get_settings.cache_clear()
    reset_engine()
    import kural.events as events

    events._client = None
    del redis_client

    from alembic import command
    from alembic.config import Config

    cfg = Config("alembic.ini")
    command.upgrade(cfg, "head")

    from kural.checkpoint import checkpointer_for

    with checkpointer_for() as saver:
        saver.setup()

    engine = create_engine(db_url)
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    session = factory()
    try:
        yield session
        session.commit()
    finally:
        session.close()
        engine.dispose()
        reset_engine()
        get_settings.cache_clear()
