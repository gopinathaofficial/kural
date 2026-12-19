"""Live studio path. Skipped unless DeepSeek, platform credentials, and browser logins exist."""

from __future__ import annotations

import os

import httpx
import pytest

from kural.config import get_settings

pytestmark = pytest.mark.e2e


def _live_ready() -> tuple[bool, str]:
    settings = get_settings()
    if not settings.deepseek_api_key.get_secret_value().strip():
        return False, "missing DeepSeek key"
    creds = [
        bool(settings.yt_client_id and settings.yt_client_secret.get_secret_value()),
        bool(settings.ig_user_id),
        bool(settings.x_client_id and settings.x_client_secret.get_secret_value()),
        bool(settings.linkedin_client_id and settings.linkedin_client_secret.get_secret_value()),
    ]
    if not all(creds):
        return False, "missing platform credentials"
    if os.environ.get("KURAL_BROWSER_LOGGED_IN", "") != "1":
        return False, "X/LinkedIn browser logins are not present"
    return True, ""


@pytest.mark.skipif(not _live_ready()[0], reason=_live_ready()[1] or "live credentials missing")
def test_studio_live_research(api: httpx.Client) -> None:
    scan = api.post("/api/radar/scan", json={})
    scan.raise_for_status()
    ideas = api.get("/api/ideas")
    ideas.raise_for_status()
    assert len(ideas.json()) >= 1
    top = ideas.json()[0]
    created = api.post(
        f"/api/ideas/{top['id']}/project",
        json={"formats": ["reel", "carousel", "image_post", "thread", "linkedin", "yt_long", "blog"]},
    )
    created.raise_for_status()
    run_id = created.json()["run_id"]
    detail = api.get(f"/api/runs/{run_id}")
    detail.raise_for_status()
    assert detail.json().get("id") == run_id
