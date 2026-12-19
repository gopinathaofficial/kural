"""Settings, health of integrations, and OAuth."""

from __future__ import annotations

from typing import Any

import httpx
from fastapi import APIRouter, HTTPException
from fastapi.responses import RedirectResponse
from pydantic import BaseModel

from kural.config import get_settings
from kural.db.session import session_scope
from kural.publish.tokens import has_token, save_token
from kural.publish.youtube import oauth_flow
from kural.settings_store import resolved_branding, save_overrides

router = APIRouter(tags=["settings"])


class SettingsPatch(BaseModel):
    brand: str | None = None
    handle: str | None = None
    voice: str | None = None


class InstagramTokenBody(BaseModel):
    token: str
    ig_user_id: str | None = None


@router.get("/settings/status")
async def settings_status() -> dict[str, Any]:
    settings = get_settings()
    branding = resolved_branding(settings)
    searxng = await _http_ok(f"{settings.searxng_url.rstrip('/')}/healthz")
    renderer = await _http_ok(f"{settings.renderer_url.rstrip('/')}/health")
    youtube = False
    instagram = False
    try:
        with session_scope() as session:
            youtube = has_token(session, "youtube")
            instagram = has_token(session, "instagram")
    except Exception:
        youtube = False
        instagram = False
    key_ok = bool(settings.deepseek_api_key.get_secret_value().strip()) or settings.fake_llm
    return {
        "deepseek": key_ok,
        "searxng": searxng,
        "renderer": renderer,
        "youtube": youtube,
        "instagram": instagram,
        "brand": branding["brand"],
        "handle": branding["handle"],
        "voice": branding["voice"],
    }


@router.patch("/settings")
def patch_settings(body: SettingsPatch) -> dict[str, str]:
    saved = save_overrides(body.model_dump())
    branding = resolved_branding()
    branding.update({k: str(v) for k, v in saved.items() if k in branding})
    return branding


@router.get("/auth/youtube/start")
def youtube_start() -> RedirectResponse:
    try:
        flow = oauth_flow()
    except RuntimeError as exc:
        raise HTTPException(400, str(exc)) from exc
    url, _state = flow.authorization_url(access_type="offline", prompt="consent")
    return RedirectResponse(url)


@router.get("/auth/youtube/callback")
def youtube_callback(code: str | None = None, error: str | None = None) -> dict[str, str]:
    if error:
        raise HTTPException(400, error)
    if not code:
        raise HTTPException(400, "missing code")
    flow = oauth_flow()
    flow.fetch_token(code=code)
    creds = flow.credentials
    payload = {
        "token": creds.token,
        "refresh_token": creds.refresh_token,
        "token_uri": creds.token_uri,
        "client_id": creds.client_id,
        "scopes": list(creds.scopes or []),
    }
    with session_scope() as session:
        save_token(session, "youtube", payload)
    return {"status": "connected", "platform": "youtube"}


@router.post("/auth/instagram/token")
def instagram_token(body: InstagramTokenBody) -> dict[str, str]:
    settings = get_settings()
    payload = {
        "token": body.token,
        "ig_user_id": body.ig_user_id or settings.ig_user_id,
    }
    with session_scope() as session:
        save_token(session, "instagram", payload)
    return {"status": "connected", "platform": "instagram"}


async def _http_ok(url: str) -> bool:
    try:
        async with httpx.AsyncClient(timeout=3.0) as client:
            resp = await client.get(url)
        return resp.status_code == 200
    except Exception:
        return False
