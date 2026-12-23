"""Shared fixtures. DB tests run only on scripts/test-db.sh."""

from __future__ import annotations

import os
from collections.abc import Iterator

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session, sessionmaker

# Set before anything imports settings. Tests must never reach the personal library.
os.environ["KURAL_AUTH"] = "0"
os.environ["KURAL_TRACING"] = "0"
os.environ["KURAL_FAKE_GPU"] = "1"
os.environ["DATABASE_URL"] = "postgresql+psycopg://none:none@127.0.0.1:9/none"
os.environ["REDIS_URL"] = "redis://127.0.0.1:9/0"


def postgres_url() -> str | None:
    """Only the throwaway database from scripts/test-db.sh counts."""
    url = os.environ.get("KURAL_TEST_DATABASE_URL")
    if not url:
        return None
    if not (make_url(url).database or "").endswith("_test"):
        pytest.exit("KURAL_TEST_DATABASE_URL must name a database that ends in _test", 2)
    engine = create_engine(url, pool_pre_ping=True)
    with engine.connect() as conn:
        conn.execute(text("SELECT 1"))
    engine.dispose()
    return url


@pytest.fixture(scope="session")
def db_url() -> str:
    url = postgres_url()
    if url is None:
        pytest.skip("start it with scripts/test-db.sh up")
    return url


@pytest.fixture
def db_session(db_url: str, monkeypatch: pytest.MonkeyPatch) -> Iterator[Session]:
    monkeypatch.setenv("DATABASE_URL", db_url)
    monkeypatch.setenv(
        "REDIS_URL", os.environ.get("KURAL_TEST_REDIS_URL", "redis://127.0.0.1:9/0")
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
