"""Settings, health of integrations, and OAuth."""

from __future__ import annotations

from typing import Any

import httpx
from fastapi import APIRouter, HTTPException
from fastapi.responses import RedirectResponse
from pydantic import BaseModel

from kural.config import get_settings
from kural.db.session import session_scope
from kural.publish.accounts import (
    exchange_linkedin_code,
    exchange_x_code,
    persist_oauth_tokens,
    save_instagram_token,
)
from kural.publish.linkedin import LI_AUTHORIZE, LI_SCOPES
from kural.publish.tokens import has_token, save_token
from kural.publish.x import authorize_url, pkce_pair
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
        persist_oauth_tokens(
            session,
            "youtube",
            {
                **payload,
                "access_token": payload["token"],
                "display_name": "YouTube",
            },
        )
    return {"status": "connected", "platform": "youtube"}


@router.post("/auth/instagram/token")
def instagram_token(body: InstagramTokenBody) -> dict[str, str]:
    settings = get_settings()
    with session_scope() as session:
        save_instagram_token(session, body.token, body.ig_user_id or settings.ig_user_id, settings)
    return {"status": "connected", "platform": "instagram"}


_X_PKCE: dict[str, str] = {}


@router.get("/auth/x/start")
def x_start() -> RedirectResponse:
    settings = get_settings()
    if not settings.x_client_id:
        raise HTTPException(400, "X_CLIENT_ID must be set")
    verifier, challenge = pkce_pair()
    state = secrets_token()
    _X_PKCE[state] = verifier
    url = authorize_url(
        client_id=settings.x_client_id,
        redirect_uri=settings.x_redirect_uri,
        state=state,
        challenge=challenge,
    )
    return RedirectResponse(url)


@router.get("/auth/x/callback")
async def x_callback(
    code: str | None = None, state: str | None = None, error: str | None = None
) -> dict[str, str]:
    if error:
        raise HTTPException(400, error)
    if not code or not state:
        raise HTTPException(400, "missing code")
    verifier = _X_PKCE.pop(state, "")
    if not verifier:
        raise HTTPException(400, "unknown state")
    tokens = await exchange_x_code(code, verifier)
    with session_scope() as session:
        persist_oauth_tokens(session, "x", tokens)
    return {"status": "connected", "platform": "x"}


@router.get("/auth/linkedin/start")
def linkedin_start() -> RedirectResponse:
    settings = get_settings()
    if not settings.linkedin_client_id:
        raise HTTPException(400, "LINKEDIN_CLIENT_ID must be set")
    from urllib.parse import urlencode

    query = urlencode(
        {
            "response_type": "code",
            "client_id": settings.linkedin_client_id,
            "redirect_uri": settings.linkedin_redirect_uri,
            "scope": LI_SCOPES,
            "state": secrets_token(),
        }
    )
    return RedirectResponse(f"{LI_AUTHORIZE}?{query}")


@router.get("/auth/linkedin/callback")
async def linkedin_callback(code: str | None = None, error: str | None = None) -> dict[str, str]:
    if error:
        raise HTTPException(400, error)
    if not code:
        raise HTTPException(400, "missing code")
    tokens = await exchange_linkedin_code(code)
    with session_scope() as session:
        persist_oauth_tokens(session, "linkedin", tokens)
    return {"status": "connected", "platform": "linkedin"}


def secrets_token() -> str:
    import secrets

    return secrets.token_urlsafe(24)


async def _http_ok(url: str) -> bool:
    try:
        async with httpx.AsyncClient(timeout=3.0) as client:
            resp = await client.get(url)
        return resp.status_code == 200
    except Exception:
        return False
