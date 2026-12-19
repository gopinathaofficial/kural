"""Weekly insights aggregation and report generation."""

from __future__ import annotations

from collections import defaultdict
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from jinja2 import Environment, FileSystemLoader, StrictUndefined
from langchain_core.messages import HumanMessage
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from ulid import ULID

from kural.db.models import Notification, PostFeature, PostMetric, PostRow
from kural.llm.client import structured
from kural.llm.runtime import llm_pair

_ENV = Environment(
    loader=FileSystemLoader(Path(__file__).parent / "prompts"),
    undefined=StrictUndefined,
    autoescape=False,
    trim_blocks=True,
    lstrip_blocks=True,
)


class InsightRecommendation(BaseModel):
    action: str
    evidence: str
    expected_effect: str


class InsightsReport(BaseModel):
    summary: str
    wins: list[str] = Field(default_factory=list)
    losses: list[str] = Field(default_factory=list)
    recommendations: list[InsightRecommendation] = Field(default_factory=list)


def aggregate_last_28(session: Session) -> dict[str, Any]:
    cutoff = datetime.now(UTC) - timedelta(days=28)
    latest: dict[str, PostMetric] = {}
    for metric in session.scalars(select(PostMetric).order_by(PostMetric.ts.asc())):
        latest[metric.post_id] = metric
    by_pillar: dict[str, int] = defaultdict(int)
    by_format: dict[str, int] = defaultdict(int)
    by_hook: dict[str, int] = defaultdict(int)
    by_hour: dict[str, int] = defaultdict(int)
    for post_id, metric in latest.items():
        if metric.ts is not None:
            ts = metric.ts if metric.ts.tzinfo else metric.ts.replace(tzinfo=UTC)
            if ts < cutoff:
                continue
        feature = session.get(PostFeature, post_id)
        views = int(metric.views or 0)
        if feature:
            by_pillar[str(feature.pillar or "unknown")] += views
            by_format[str(feature.format or "unknown")] += views
            by_hook[str(feature.hook_type or "unknown")] += views
            by_hour[str(feature.hour if feature.hour is not None else "na")] += views
        else:
            post = session.get(PostRow, post_id)
            by_format[str(post.format if post else "unknown")] += views
    return {
        "by_pillar": dict(by_pillar),
        "by_format": dict(by_format),
        "by_hook": dict(by_hook),
        "by_hour": dict(by_hour),
    }


def generate_insights(session: Session, llm: Any | None = None) -> InsightsReport:
    stats = aggregate_last_28(session)
    prompt = _ENV.get_template("analytics_insights.j2").render(stats=stats)
    model = llm
    if model is None:
        _chat, reasoner = llm_pair()
        model = reasoner
    report = structured(
        model,
        InsightsReport,
        [HumanMessage(content=prompt)],
        node="analytics_insights",
    )
    if len(report.recommendations) < 3:
        while len(report.recommendations) < 3:
            report.recommendations.append(
                InsightRecommendation(
                    action="Keep the current posting cadence",
                    evidence="Not enough variance in the last 28 days",
                    expected_effect="Stable reach",
                )
            )
    session.add(
        Notification(
            id=str(ULID()),
            level="info",
            title="Weekly insights",
            body=report.summary,
            link="/analytics",
        )
    )
    session.flush()
    _store_latest(report)
    return report


_LATEST: InsightsReport | None = None


def _store_latest(report: InsightsReport) -> None:
    global _LATEST
    _LATEST = report


def latest_insights() -> dict[str, Any] | None:
    if _LATEST is None:
        return None
    return _LATEST.model_dump()
