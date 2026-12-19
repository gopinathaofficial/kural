import pytest

from kural.config import Settings


def test_env_overrides_and_psycopg_dsn(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://u:p@db:5432/x")
    monkeypatch.setenv("AUTO_APPROVE", "true")
    monkeypatch.setenv("MODEL_CHAT", "deepseek-chat-test")
    s = Settings(_env_file=None)  # type: ignore[call-arg]
    assert s.auto_approve is True
    assert s.model_chat == "deepseek-chat-test"
    assert s.psycopg_dsn == "postgresql://u:p@db:5432/x"


def test_defaults_are_safe() -> None:
    s = Settings(_env_file=None)  # type: ignore[call-arg]
    assert s.publish_dry_run is True
    assert s.yt_privacy_status == "private"
