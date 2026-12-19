"""Log-scaled engagement scores and the combined source rank."""

from __future__ import annotations

import math
from datetime import UTC, datetime

from kural.config import get_settings
from kural.connectors.base import SourceDoc
from kural.tools.search import domain_of, score_domain

# Per-type caps used to normalize log engagement into 0..1.
_NORMS: dict[str, float] = {
    "reddit": math.log1p(50_000) + 0.5 * math.log1p(10_000),
    "github": math.log1p(200_000),
    "hn": math.log1p(2_000) + 0.5 * math.log1p(1_000),
    "youtube": math.log1p(10_000_000),
    "stackoverflow": math.log1p(5_000) + 0.3 * math.log1p(50_000),
    "devto": math.log1p(5_000) + 0.5 * math.log1p(1_000),
    "hf_papers": math.log1p(2_000),
    "lobsters": math.log1p(500) + 0.5 * math.log1p(200),
    "x": math.log1p(100_000) + 0.4 * math.log1p(20_000),
    "linkedin": math.log1p(20_000) + 0.4 * math.log1p(5_000),
    "web": 3.0,
    "arxiv": 1.0,
    "rss": 1.0,
}

_TRUST: dict[str, float] = {
    "web": 0.55,
    "reddit": 0.45,
    "github": 0.8,
    "hn": 0.6,
    "youtube": 0.5,
    "stackoverflow": 0.75,
    "devto": 0.5,
    "arxiv": 0.85,
    "hf_papers": 0.8,
    "lobsters": 0.6,
    "rss": 0.7,
    "x": 0.35,
    "linkedin": 0.35,
}


def _i(engagement: dict[str, int], *keys: str) -> int:
    for key in keys:
        if key in engagement:
            try:
                return int(engagement[key])
            except (TypeError, ValueError):
                return 0
    return 0


def raw_engagement(doc: SourceDoc) -> float:
    e = doc.engagement
    kind = doc.source_type
    if kind == "reddit":
        return math.log1p(_i(e, "score")) + 0.5 * math.log1p(_i(e, "comments"))
    if kind == "github":
        return math.log1p(_i(e, "stars"))
    if kind == "hn":
        comments = _i(e, "num_comments", "comments")
        return math.log1p(_i(e, "points", "score")) + 0.5 * math.log1p(comments)
    if kind == "youtube":
        return math.log1p(_i(e, "views")) + 0.3 * math.log1p(_i(e, "likes"))
    if kind == "stackoverflow":
        return (
            math.log1p(_i(e, "score"))
            + 0.4 * math.log1p(_i(e, "answers"))
            + 0.2 * math.log1p(_i(e, "views"))
        )
    if kind == "devto":
        return math.log1p(_i(e, "reactions")) + 0.5 * math.log1p(_i(e, "comments"))
    if kind == "hf_papers":
        return math.log1p(_i(e, "upvotes"))
    if kind == "lobsters":
        return math.log1p(_i(e, "score")) + 0.5 * math.log1p(_i(e, "comments"))
    if kind == "x":
        return (
            math.log1p(_i(e, "likes"))
            + 0.5 * math.log1p(_i(e, "reposts"))
            + 0.3 * math.log1p(_i(e, "replies"))
        )
    if kind == "linkedin":
        return math.log1p(_i(e, "reactions", "likes")) + 0.4 * math.log1p(_i(e, "comments"))
    if kind == "web":
        return float(_i(e, "domain_score") or 0)
    return 0.0


def engagement_score(doc: SourceDoc) -> float:
    """Log-scaled engagement normalized per source type to the range 0..1."""
    raw = raw_engagement(doc)
    cap = _NORMS.get(doc.source_type, 10.0) or 1.0
    return max(0.0, min(1.0, raw / cap))


def recency_score(published_at: datetime | None, *, now: datetime | None = None) -> float:
    """Exponential decay with a 30-day half-life."""
    if published_at is None:
        return 0.4
    current = now or datetime.now(UTC)
    stamp = published_at if published_at.tzinfo else published_at.replace(tzinfo=UTC)
    age_days = max(0.0, (current - stamp).total_seconds() / 86400.0)
    return math.exp(-math.log(2) * age_days / 30.0)


def source_trust(doc: SourceDoc) -> float:
    if doc.source_type == "web":
        settings = get_settings()
        domain = domain_of(doc.url)
        scored = score_domain(domain, 1.0, settings)
        return max(0.0, min(1.0, scored / 3.0))
    return _TRUST.get(doc.source_type, 0.5)


def combined_score(doc: SourceDoc, *, now: datetime | None = None) -> float:
    """0.5*trust + 0.3*engagement + 0.2*recency."""
    return (
        0.5 * source_trust(doc)
        + 0.3 * engagement_score(doc)
        + 0.2 * recency_score(doc.published_at, now=now)
    )
