"""Platform account storage, token migration, and OAuth helpers."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session
from ulid import ULID

from kural.config import Settings, get_settings
from kural.crypto import decrypt_blob, encrypt_blob
from kural.db.models import PlatformAccount
from kural.publish.instagram import GRAPH, IG_REFRESH
from kural.publish.linkedin import LI_SCOPES, LI_TOKEN, LI_USERINFO
from kural.publish.tokens import load_token, save_token
from kural.publish.x import X_SCOPES, X_TOKEN, X_USERS_ME, month_post_count
from kural.publish.youtube import SCOPES as YT_SCOPES

PLATFORMS = ("instagram", "youtube", "x", "linkedin")
IG_REFRESH_EVERY = timedelta(days=50)
LI_TOKEN_DAYS = 60


def _enc(value: str) -> str:
    return encrypt_blob(value.encode()).decode()


def _dec(value: str | None) -> str:
    if not value:
        return ""
    return decrypt_blob(value.encode()).decode()


def upsert_account(
    session: Session,
    platform: str,
    *,
    account_id: str = "",
    display_name: str = "",
    scopes: list[str] | None = None,
    token: str = "",
    refresh: str | None = None,
    expires_at: datetime | None = None,
    meta: dict[str, Any] | None = None,
) -> PlatformAccount:
    row = session.scalars(
        select(PlatformAccount).where(PlatformAccount.platform == platform)
    ).first()
    if row is None:
        row = PlatformAccount(id=str(ULID()), platform=platform)
    row.account_id = account_id
    row.display_name = display_name
    row.scopes = scopes
    if token:
        row.token_enc = _enc(token)
    if refresh:
        row.refresh_enc = _enc(refresh)
    row.expires_at = expires_at
    if meta is not None:
        row.meta = meta
    session.add(row)
    session.flush()
    return row


def get_account(session: Session, platform: str) -> PlatformAccount | None:
    migrate_legacy_tokens(session)
    return session.scalars(
        select(PlatformAccount).where(PlatformAccount.platform == platform)
    ).first()


def account_token(session: Session, platform: str) -> dict[str, Any] | None:
    row = get_account(session, platform)
    if row is None or not row.token_enc:
        legacy = load_token(session, platform)
        return legacy
    payload: dict[str, Any] = {
        "token": _dec(row.token_enc),
        "refresh_token": _dec(row.refresh_enc) if row.refresh_enc else None,
        "account_id": row.account_id,
        "display_name": row.display_name,
        "scopes": list(row.scopes or []),
        "expires_at": row.expires_at.isoformat() if row.expires_at else None,
        **dict(row.meta or {}),
    }
    return payload


def migrate_legacy_tokens(session: Session) -> None:
    for platform in ("instagram", "youtube"):
        existing = session.scalars(
            select(PlatformAccount).where(PlatformAccount.platform == platform)
        ).first()
        if existing is not None:
            continue
        legacy = load_token(session, platform)
        if not legacy:
            continue
        token = str(legacy.get("token") or legacy.get("access_token") or "")
        upsert_account(
            session,
            platform,
            account_id=str(legacy.get("ig_user_id") or legacy.get("account_id") or ""),
            display_name=str(legacy.get("display_name") or platform),
            scopes=list(legacy.get("scopes") or []),
            token=token,
            refresh=str(legacy.get("refresh_token") or "") or None,
            meta={k: v for k, v in legacy.items() if k not in {"token", "refresh_token"}},
        )


def list_accounts(session: Session, settings: Settings | None = None) -> list[dict[str, Any]]:
    cfg = settings or get_settings()
    migrate_legacy_tokens(session)
    rows = {row.platform: row for row in session.scalars(select(PlatformAccount)).all()}
    out: list[dict[str, Any]] = []
    for platform in PLATFORMS:
        row = rows.get(platform)
        item: dict[str, Any] = {
            "id": row.id if row else None,
            "account_id": row.account_id if row else None,
            "platform": platform,
            "connected": bool(row and row.token_enc),
            "display_name": row.display_name if row else "",
            "expires_at": row.expires_at.isoformat() if row and row.expires_at else None,
            "scopes": list(row.scopes or []) if row else [],
        }
        if platform == "x":
            item["quota"] = {
                "used": month_post_count(session),
                "limit": 500,
            }
        if platform == "linkedin" and row and row.expires_at:
            item["reconnect"] = row.expires_at <= datetime.now(UTC) + timedelta(days=7)
        out.append(item)
    del cfg
    return out


def disconnect(session: Session, platform: str) -> None:
    row = session.scalars(
        select(PlatformAccount).where(PlatformAccount.platform == platform)
    ).first()
    if row is not None:
        session.delete(row)
        session.flush()


def save_instagram_token(
    session: Session, token: str, ig_user_id: str, settings: Settings | None = None
) -> None:
    cfg = settings or get_settings()
    save_token(session, "instagram", {"token": token, "ig_user_id": ig_user_id or cfg.ig_user_id})
    upsert_account(
        session,
        "instagram",
        account_id=ig_user_id or cfg.ig_user_id,
        display_name="Instagram",
        token=token,
        expires_at=datetime.now(UTC) + timedelta(days=60),
        meta={"ig_user_id": ig_user_id or cfg.ig_user_id, "graph_host": "graph.facebook.com"},
    )


async def refresh_instagram(session: Session, client: httpx.AsyncClient | None = None) -> None:
    row = get_account(session, "instagram")
    if row is None or not row.token_enc:
        return
    meta = dict(row.meta or {})
    host = str(meta.get("graph_host") or "graph.facebook.com")
    token = _dec(row.token_enc)
    own = client is None
    http = client or httpx.AsyncClient(timeout=30.0)
    try:
        if "instagram.com" in host:
            resp = await http.get(
                IG_REFRESH, params={"grant_type": "ig_refresh_token", "access_token": token}
            )
        else:
            resp = await http.get(
                f"{GRAPH.rsplit('/', 1)[0]}/oauth/access_token",
                params={
                    "grant_type": "fb_exchange_token",
                    "fb_exchange_token": token,
                },
            )
        if resp.status_code >= 400:
            return
        payload = resp.json()
        new_token = str(payload.get("access_token") or token)
        expires_in = int(payload.get("expires_in") or 60 * 24 * 3600)
        row.token_enc = _enc(new_token)
        row.expires_at = datetime.now(UTC) + timedelta(seconds=expires_in)
        session.add(row)
        session.flush()
    finally:
        if own:
            await http.aclose()


async def exchange_x_code(
    code: str,
    verifier: str,
    settings: Settings | None = None,
    client: httpx.AsyncClient | None = None,
) -> dict[str, Any]:
    cfg = settings or get_settings()
    own = client is None
    http = client or httpx.AsyncClient(timeout=30.0)
    try:
        secret = cfg.x_client_secret.get_secret_value()
        token_data = {
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": cfg.x_redirect_uri,
            "code_verifier": verifier,
            "client_id": cfg.x_client_id,
        }
        if secret:
            resp = await http.post(X_TOKEN, data=token_data, auth=(cfg.x_client_id, secret))
        else:
            resp = await http.post(X_TOKEN, data=token_data)
        resp.raise_for_status()
        tokens = resp.json()
        if not isinstance(tokens, dict):
            raise RuntimeError("X token response was not an object")
        me = await http.get(
            X_USERS_ME, headers={"Authorization": f"Bearer {tokens.get('access_token')}"}
        )
        me.raise_for_status()
        user = (me.json().get("data") or {}) if isinstance(me.json(), dict) else {}
        tokens["account_id"] = str(user.get("id") or "")
        tokens["username"] = str(user.get("username") or "")
        tokens["display_name"] = str(user.get("name") or user.get("username") or "X")
        return dict(tokens)
    finally:
        if own:
            await http.aclose()


async def refresh_x(
    refresh_token: str,
    settings: Settings | None = None,
    client: httpx.AsyncClient | None = None,
) -> dict[str, Any]:
    cfg = settings or get_settings()
    own = client is None
    http = client or httpx.AsyncClient(timeout=30.0)
    try:
        resp = await http.post(
            X_TOKEN,
            data={
                "grant_type": "refresh_token",
                "refresh_token": refresh_token,
                "client_id": cfg.x_client_id,
            },
        )
        resp.raise_for_status()
        payload = resp.json()
        return payload if isinstance(payload, dict) else {}
    finally:
        if own:
            await http.aclose()


async def exchange_linkedin_code(
    code: str,
    settings: Settings | None = None,
    client: httpx.AsyncClient | None = None,
) -> dict[str, Any]:
    cfg = settings or get_settings()
    own = client is None
    http = client or httpx.AsyncClient(timeout=30.0)
    try:
        resp = await http.post(
            LI_TOKEN,
            data={
                "grant_type": "authorization_code",
                "code": code,
                "redirect_uri": cfg.linkedin_redirect_uri,
                "client_id": cfg.linkedin_client_id,
                "client_secret": cfg.linkedin_client_secret.get_secret_value(),
            },
        )
        resp.raise_for_status()
        tokens = resp.json()
        if not isinstance(tokens, dict):
            raise RuntimeError("LinkedIn token response was not an object")
        info = await http.get(
            LI_USERINFO, headers={"Authorization": f"Bearer {tokens.get('access_token')}"}
        )
        info.raise_for_status()
        profile = info.json() if isinstance(info.json(), dict) else {}
        sub = str(profile.get("sub") or "")
        tokens["account_id"] = sub
        tokens["person_urn"] = f"urn:li:person:{sub}"
        tokens["display_name"] = str(profile.get("name") or "LinkedIn")
        tokens["scopes"] = LI_SCOPES.split()
        return dict(tokens)
    finally:
        if own:
            await http.aclose()


def persist_oauth_tokens(session: Session, platform: str, tokens: dict[str, Any]) -> None:
    expires_in = int(
        tokens.get("expires_in") or (LI_TOKEN_DAYS * 86400 if platform == "linkedin" else 7200)
    )
    scopes = tokens.get("scopes")
    if isinstance(scopes, str):
        scope_list = scopes.split()
    elif isinstance(scopes, list):
        scope_list = [str(item) for item in scopes]
    else:
        scope_list = YT_SCOPES if platform == "youtube" else X_SCOPES.split()
    meta: dict[str, Any] = {
        key: tokens[key] for key in ("person_urn", "username", "ig_user_id") if key in tokens
    }
    upsert_account(
        session,
        platform,
        account_id=str(tokens.get("account_id") or ""),
        display_name=str(tokens.get("display_name") or platform),
        scopes=scope_list,
        token=str(tokens.get("access_token") or tokens.get("token") or ""),
        refresh=str(tokens.get("refresh_token") or "") or None,
        expires_at=datetime.now(UTC) + timedelta(seconds=expires_in),
        meta=meta,
    )
    save_token(session, platform, tokens)


def dump_account_debug(row: PlatformAccount) -> dict[str, Any]:
    return {"platform": row.platform, "connected": bool(row.token_enc)}
