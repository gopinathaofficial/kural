import pytest
from sqlalchemy import create_engine, text

pytestmark = pytest.mark.db

EXPECTED_TABLES = {
    "brand_kits",
    "templates",
    "projects",
    "ideas",
    "trend_items",
    "source_docs",
    "assets",
    "asset_versions",
    "media",
    "edits",
    "voice_profiles",
    "voice_samples",
    "platform_accounts",
    "post_metrics",
    "post_features",
    "comments",
    "kb_documents",
    "kb_chunks",
    "persona",
    "jobs",
    "browser_sessions",
    "browser_audit",
    "notifications",
}


def test_upgrade_head_creates_vector_and_studio_tables(
    db_url: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    from alembic import command
    from alembic.config import Config

    from kural.config import get_settings

    monkeypatch.setenv("DATABASE_URL", db_url)
    get_settings.cache_clear()

    cfg = Config("alembic.ini")
    command.upgrade(cfg, "head")
    engine = create_engine(db_url)
    with engine.connect() as conn:
        ext = conn.execute(
            text("SELECT extname FROM pg_extension WHERE extname = 'vector'")
        ).scalar()
        assert ext == "vector"
        rows = conn.execute(text("SELECT tablename FROM pg_tables WHERE schemaname = 'public'"))
        tables = {row[0] for row in rows}
    engine.dispose()
    missing = EXPECTED_TABLES - tables
    assert not missing, f"missing tables: {sorted(missing)}"
