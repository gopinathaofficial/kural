"""Record every request, and write each change to the audit history."""

from __future__ import annotations

import asyncio
import json
from typing import Any

from starlette.types import ASGIApp, Message, Receive, Scope, Send

from kural.telemetry.audit import audit
from kural.telemetry.redact import redact_query
from kural.telemetry.trace import annotate, span, trace_id

SAFE = {"GET", "HEAD", "OPTIONS"}
QUIET = ("/api/health", "/api/traces", "/api/audit", "/api/auth/status")
BODY_LIMIT = 256 * 1024


def _body(raw: bytes, content_type: str, path: str) -> Any:
    if "/auth/" in path:
        return "[sign-in details removed]"
    if not raw or "json" not in content_type:
        return None
    try:
        return json.loads(raw)
    except ValueError:
        return "[not valid JSON]"


class TraceMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        path, method = str(scope["path"]), str(scope["method"])
        change = method not in SAFE
        if not change and (path.startswith(QUIET) or path.endswith("/events")):
            await self.app(scope, receive, send)
            return
        headers = {k.decode("latin1").lower(): v.decode("latin1") for k, v in scope["headers"]}
        content_type = headers.get("content-type", "")
        chunks: list[bytes] = []
        size = 0
        status = 500

        async def listen() -> Message:
            nonlocal size
            message = await receive()
            if change and message["type"] == "http.request" and "json" in content_type:
                chunk = message.get("body", b"")
                size += len(chunk)
                if size <= BODY_LIMIT:
                    chunks.append(chunk)
            return message

        async def reply(message: Message) -> None:
            nonlocal status
            if message["type"] == "http.response.start":
                status = int(message["status"])
                if current := trace_id():
                    message["headers"] = [
                        *message.get("headers", []), (b"x-trace-id", current.encode()),
                    ]
            await send(message)

        with span("http", f"{method} {path}", parent=headers.get("traceparent")) as current:
            query = redact_query(path, scope.get("query_string", b"").decode("latin1"))
            try:
                await self.app(scope, listen, reply)
            finally:
                who = str(scope.get("state", {}).get("actor", "visitor"))
                raw = b"" if size > BODY_LIMIT else b"".join(chunks)
                body = _body(raw, content_type, path) if change else None
                pattern = str(getattr(scope.get("route"), "path", "") or path)
                if path.startswith("/api/") and not pattern.startswith("/api/"):
                    pattern = f"/api{pattern}"
                annotate(current, actor=who, status_code=status, query=query or None, body=body,
                         route=pattern)
                if status >= 500:
                    from opentelemetry.trace import Status, StatusCode

                    current.set_status(Status(StatusCode.ERROR, f"HTTP {status}"))
                if change:
                    detail = {"status": status, "query": query, "body": body,
                              "truncated": size > BODY_LIMIT}
                    await asyncio.shield(asyncio.to_thread(
                        audit, f"{method} {pattern}", path,
                        outcome="ok" if status < 400 else "refused" if status < 500 else "error",
                        detail=detail, by=who,
                    ))
