"""Public signed-media app. Serves only files under allowed /data subtrees."""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from itsdangerous import BadSignature, SignatureExpired

from kural.config import get_settings
from kural.public_media_sign import MAX_AGE_S, serializer

app = FastAPI(title="Kural public media", docs_url=None, redoc_url=None, openapi_url=None)

ALLOWED_PREFIXES = ("posts", "jobs", "edits", "images")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


def _resolve_allowed(rel_path: str) -> Path:
    data_dir = Path(get_settings().data_dir).resolve()
    candidate = (data_dir / rel_path).resolve()
    try:
        relative = candidate.relative_to(data_dir)
    except ValueError as exc:
        raise HTTPException(403, "path is outside the data directory") from exc
    if not relative.parts or relative.parts[0] not in ALLOWED_PREFIXES:
        raise HTTPException(403, "path is not in an allowed media directory")
    if not candidate.is_file():
        raise HTTPException(404, "file not found")
    return candidate


@app.get("/public/{token}")
def public_file(token: str) -> FileResponse:
    try:
        rel_path = serializer().loads(token, max_age=MAX_AGE_S)
    except SignatureExpired as exc:
        raise HTTPException(403, "token expired") from exc
    except BadSignature as exc:
        raise HTTPException(403, "invalid token") from exc
    if not isinstance(rel_path, str):
        raise HTTPException(403, "invalid token")
    return FileResponse(_resolve_allowed(rel_path))
