"""One owner, one password. Requests come from the owner (cookie) or an agent (bearer token).

Forgotten password: ``docker compose exec api python -m kural.auth reset`` and choose a new one.
"""

from __future__ import annotations

import asyncio
import hashlib
import hmac
import secrets
import sys
import time
from typing import Annotated
from urllib.parse import urlsplit

from fastapi import APIRouter, HTTPException, Request, Response
from itsdangerous import BadSignature, URLSafeTimedSerializer
from pydantic import BaseModel, Field, StringConstraints
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from starlette.requests import HTTPConnection
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from kural.config import get_settings
from kural.db.models import Owner
from kural.db.session import session_scope
from kural.telemetry.trace import set_actor

COOKIE = "kural_session"
MAX_AGE = 30 * 86400
OPEN = {"/api/health", "/api/health/live", "/api/health/ready", "/api/auth/status",
        "/api/auth/login", "/api/auth/setup"}
RUNNER = "/api/runner/link"  # the runner's token opens this, and handing in files. Nothing else.
RUNNER_FILES = "/api/runner/files/"
SAFE = {"GET", "HEAD", "OPTIONS"}
TRIES, WAIT_S = 5, 60.0

router = APIRouter(prefix="/auth", tags=["access"])
_failures: list[float] = []


class PasswordIn(BaseModel):
    password: Annotated[str, StringConstraints(min_length=1, max_length=200)]


class NewPasswordIn(BaseModel):
    password: str = Field(min_length=10, max_length=200)


class AccessOut(BaseModel):
    enabled: bool
    configured: bool
    signed_in: bool


def hash_password(password: str, salt: bytes | None = None) -> str:
    salt = salt or secrets.token_bytes(16)
    key = hashlib.scrypt(password.encode(), salt=salt, n=2**15, r=8, p=1, maxmem=2**26)
    return f"scrypt${salt.hex()}${key.hex()}"


def check_password(password: str, stored: str) -> bool:
    _, salt, _ = stored.split("$")
    return hmac.compare_digest(hash_password(password, bytes.fromhex(salt)), stored)


def _owner() -> tuple[str, str] | None:
    with session_scope() as session:
        row = session.get(Owner, 1)
        return (row.password_hash, row.session_secret) if row else None


def _signer(secret: str) -> URLSafeTimedSerializer:
    return URLSafeTimedSerializer(secret, salt="kural-session")


def _valid(cookie: str | None) -> bool:
    if not cookie:
        return False
    owner = _owner()
    if owner is None:
        return False
    try:
        return bool(_signer(owner[1]).loads(cookie, max_age=MAX_AGE) == "owner")
    except BadSignature:
        return False


def _sign_in(response: Response, secret: str) -> None:
    response.set_cookie(
        COOKIE, _signer(secret).dumps("owner"), max_age=MAX_AGE, httponly=True, samesite="lax",
        path="/",
    )


@router.get("/status", response_model=AccessOut)
def status(request: Request) -> AccessOut:
    if not get_settings().auth_enabled:
        return AccessOut(enabled=False, configured=True, signed_in=True)
    return AccessOut(enabled=True, configured=_owner() is not None,
                     signed_in=_valid(request.cookies.get(COOKIE)))


@router.post("/setup", status_code=204)
def setup(body: NewPasswordIn, response: Response) -> None:
    secret = secrets.token_hex(32)
    try:
        with session_scope() as session:
            session.add(Owner(id=1, password_hash=hash_password(body.password),
                              session_secret=secret))
    except IntegrityError:
        raise HTTPException(409, "A password is already set. Sign in instead.") from None
    _sign_in(response, secret)


@router.post("/login", status_code=204)
def login(body: PasswordIn, response: Response) -> None:
    now = time.monotonic()
    _failures[:] = [at for at in _failures if now - at < WAIT_S]
    if len(_failures) >= TRIES:
        raise HTTPException(429, "Too many tries. Wait a minute and try again.")
    owner = _owner()
    if owner is None or not check_password(body.password, owner[0]):
        _failures.append(now)
        raise HTTPException(401, "That password isn't right.")
    _failures.clear()
    _sign_in(response, owner[1])


@router.post("/logout", status_code=204)
def logout(response: Response) -> None:
    """Sign out everywhere: a new secret makes every old cookie useless."""
    with session_scope() as session:
        if row := session.get(Owner, 1):
            row.session_secret = secrets.token_hex(32)
    response.delete_cookie(COOKIE, path="/")


class AuthMiddleware:
    """Refuse strangers, other websites (CSRF) and look-alike host names (DNS rebinding)."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "lifespan":
            await self.app(scope, receive, send)
            return
        settings = get_settings()
        state = scope.setdefault("state", {})
        if not settings.auth_enabled and not str(scope["path"]).startswith("/api/runner/"):
            state["actor"] = "owner"
            set_actor("owner")
            await self.app(scope, receive, send)
            return
        denied = await self._deny(scope)
        if denied:
            if scope["type"] == "websocket":
                await receive()
                await send({"type": "websocket.close", "code": 4401, "reason": denied[1]})
                return
            await JSONResponse({"detail": denied[1]}, denied[0])(scope, receive, send)
            return
        set_actor(str(state["actor"]))
        await self.app(scope, receive, send)

    async def _deny(self, scope: Scope) -> tuple[int, str] | None:
        settings = get_settings()
        request = HTTPConnection(scope)
        state, path = scope["state"], str(scope["path"])
        change = scope.get("method", "GET") not in SAFE or scope["type"] == "websocket"
        state["actor"] = "visitor"
        host = urlsplit(f"//{request.headers.get('host', '')}").hostname or ""
        if host not in {name.strip("[]") for name in settings.allowed_hosts}:
            return 400, "Unknown address."
        origin = request.headers.get("origin")
        if change and origin and origin not in settings.allowed_origins:
            return 403, "Requests from other sites are refused."
        scheme, _, given = request.headers.get("authorization", "").partition(" ")
        if path == RUNNER or path.startswith(RUNNER_FILES):
            token = settings.runner_token.get_secret_value()
            if len(token) < 24 or not hmac.compare_digest(given.encode(), token.encode()):
                return 401, "Unknown runner."
            state["actor"] = "runner"
            return None
        expected = settings.agent_token.get_secret_value()
        if scheme.lower() == "bearer":
            if len(expected) < 24 or not hmac.compare_digest(given.encode(), expected.encode()):
                return 401, "Unknown agent token."
            state["actor"] = "agent"
            # Agents read for now. The runner adds specific, named actions later.
            return (403, "Agents can't do this.") if change else None
        try:
            signed_in = await asyncio.to_thread(_valid, request.cookies.get(COOKIE))
        except SQLAlchemyError:
            signed_in = False
            if path not in OPEN:
                return 503, "The database isn't available."
        if signed_in:
            state["actor"] = "owner"
        if signed_in or path in OPEN:
            return None
        return 401, "Sign in to continue."


def reset() -> None:
    with session_scope() as session:
        if row := session.get(Owner, 1):
            session.delete(row)


if __name__ == "__main__":
    if sys.argv[1:] != ["reset"]:
        raise SystemExit(__doc__)
    reset()
    print("Password removed. Open Kural now and choose a new one.")
