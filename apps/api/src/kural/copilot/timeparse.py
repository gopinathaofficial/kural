"""Parse studio times in Asia/Kolkata."""

from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

IST = ZoneInfo("Asia/Kolkata")


def parse_when(text: str, now: datetime | None = None) -> datetime:
    import dateparser

    stamp = now or datetime.now(IST)
    cleaned = text.replace("IST", "").replace("ist", "").replace("Asia/Kolkata", "").strip()
    parsed = dateparser.parse(
        cleaned,
        settings={
            "PREFER_DATES_FROM": "future",
            "TIMEZONE": "Asia/Kolkata",
            "RETURN_AS_TIMEZONE_AWARE": True,
            "RELATIVE_BASE": stamp.replace(tzinfo=None),
        },
    )
    if parsed is None:
        raise ValueError(f"could not parse time: {text}")
    if not isinstance(parsed, datetime):
        raise ValueError(f"could not parse time: {text}")
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=IST)
    return parsed.astimezone(IST)
