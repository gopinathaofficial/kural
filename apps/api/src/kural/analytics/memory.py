"""Performance hints consumed by S7 hook/pack wiring and slot suggestions."""

from __future__ import annotations

from collections import defaultdict
from typing import Any

from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from kural.db.models import PostFeature, PostMetric, PostRow
from kural.db.repo import live_metrics


class PerfHints(BaseModel):
    top_hook_types: list[str] = Field(default_factory=list)
    best_slots: dict[str, list[str]] = Field(default_factory=dict)
    pillar_trends: dict[str, float] = Field(default_factory=dict)
    avoid: list[str] = Field(default_factory=list)


def performance_hints(session: Session | None = None) -> PerfHints:
    if session is None:
        try:
            from kural.db.session import session_scope

            with session_scope() as scoped:
                return _compute(scoped)
        except Exception:
            return PerfHints()
    return _compute(session)


def _compute(session: Session) -> PerfHints:
    features = {row.post_id: row for row in session.scalars(select(PostFeature)).all()}
    latest: dict[str, PostMetric] = {}
    for metric in session.scalars(live_metrics()):
        latest[metric.post_id] = metric
    hook_scores: dict[str, list[int]] = defaultdict(list)
    pillar_scores: dict[str, list[int]] = defaultdict(list)
    slot_scores: dict[str, dict[str, list[int]]] = defaultdict(lambda: defaultdict(list))
    weak: list[str] = []
    for post_id, metric in latest.items():
        feature = features.get(post_id)
        views = int(metric.views or 0)
        if feature and feature.hook_type:
            hook_scores[feature.hook_type].append(views)
        if feature and feature.pillar:
            pillar_scores[feature.pillar].append(views)
        post = session.get(PostRow, post_id)
        if (
            post is not None
            and feature
            and feature.weekday is not None
            and feature.hour is not None
        ):
            slot_scores[post.platform][f"{feature.weekday}:{feature.hour:02d}"].append(views)
        if views == 0 and metric.reach == 0:
            weak.append(post_id)
    top_hooks = sorted(
        hook_scores, key=lambda key: sum(hook_scores[key]) / len(hook_scores[key]), reverse=True
    )[:5]
    best_slots: dict[str, list[str]] = {}
    for platform, buckets in slot_scores.items():
        ranked = sorted(
            buckets, key=lambda key: sum(buckets[key]) / len(buckets[key]), reverse=True
        )
        best_slots[platform] = ranked[:3]
    pillar_trends = {
        pillar: (sum(values) / len(values) if values else 0.0)
        for pillar, values in pillar_scores.items()
    }
    avoid = []
    if hook_scores:
        worst = min(
            hook_scores, key=lambda key: sum(hook_scores[key]) / max(len(hook_scores[key]), 1)
        )
        if worst not in top_hooks[:1]:
            avoid.append(f"hook:{worst}")
    del weak
    return PerfHints(
        top_hook_types=top_hooks,
        best_slots=best_slots,
        pillar_trends=pillar_trends,
        avoid=avoid,
    )


def hints_dict(session: Session | None = None) -> dict[str, Any]:
    return performance_hints(session).model_dump()
