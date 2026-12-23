"""Remove credentials before anything is stored. Used by traces and the audit history."""

from __future__ import annotations

import re
from functools import lru_cache
from typing import Any
from urllib.parse import unquote

from pydantic import SecretStr

from kural.config import get_settings

HIDDEN = "[removed]"
_KEY = re.compile(
    r"(^|[_-])(pass(word|wd|phrase)?|secret|token|api[_-]?key|authorization|cookie|credentials?"
    r"|private[_-]?key|access[_-]?key|fernet[_-]?key|session[_-]?id|refresh)($|[_-])",
    re.IGNORECASE,
)
_CAMEL = re.compile(r"(?<=[a-z0-9])(?=[A-Z])")
# Token counts are measurements, not credentials.
_COUNT = re.compile(r"(^|_)(prompt|completion|total|input|output|max)_tokens?$", re.IGNORECASE)
_VALUES = [
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?(-----END [A-Z ]*PRIVATE KEY-----|\Z)", re.S),
    re.compile(r"\b(?:sk|pk|rk)-[A-Za-z0-9_-]{16,}"),
    re.compile(r"\b(?:gh[pousr]_|github_pat_|xox[abprs]-|AIza|ya29\.|EAA|IGQ|IGAA|AKIA)[\w./-]{12,}"),
    re.compile(r"\beyJ[\w-]{8,}\.[\w-]{8,}\.[\w-]*"),
    re.compile(r"(?i)\bbearer\s+[\w.~+/=-]{8,}"),
    re.compile(r"(?i)(?<=://)[^/\s:@]*:[^/\s@]+(?=@)"),
]
_ASSIGN = re.compile(
    r"""(?ix)(?P<key>\b[\w-]*(?:password|passwd|secret|token|api[_-]?key|access[_-]?key
        |fernet[_-]?key)["']?\s*[=:]\s*["']?)(?P<value>[^\s"'&,;}]{6,})"""
)


@lru_cache(maxsize=1)
def _known() -> tuple[str, ...]:
    """The exact secrets this install is configured with, longest first."""
    values = {
        value.get_secret_value().strip()
        for value in get_settings().__dict__.values()
        if isinstance(value, SecretStr)
    }
    return tuple(sorted((v for v in values if len(v) >= 6), key=len, reverse=True))


def secret_key(name: str) -> bool:
    snake = _CAMEL.sub("_", name)
    return bool(_KEY.search(snake)) and not _COUNT.search(snake)


def redact_text(text: str) -> str:
    text = text.replace("\x00", "").encode("utf-8", "replace").decode()  # Postgres refuses these
    for secret in _known():
        text = text.replace(secret, HIDDEN)
    for pattern in _VALUES:
        text = pattern.sub(HIDDEN, text)
    return _ASSIGN.sub(
        lambda m: m["key"] + (m["value"] if m["value"].isdigit() else HIDDEN), text
    )


def redact(value: Any, depth: int = 0) -> Any:
    if depth > 12:
        return "[too deep]"
    if isinstance(value, SecretStr):
        return HIDDEN
    if isinstance(value, str):
        return redact_text(value)
    if isinstance(value, dict):
        return {
            str(key): HIDDEN if secret_key(str(key)) and item else redact(item, depth + 1)
            for key, item in value.items()
        }
    if isinstance(value, list | tuple | set):
        return [redact(item, depth + 1) for item in value]
    if value is None or isinstance(value, bool | int | float):
        return value
    return redact_text(str(value))


def redact_query(path: str, query: str) -> str:
    """Sign-in callbacks carry one-time codes, so their whole query is dropped."""
    if not query:
        return ""
    return HIDDEN if "/auth/" in path else redact_text(unquote(query))[:2000]
