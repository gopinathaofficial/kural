"""Write post_features at publish time."""

from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from kural.db.models import Asset, PostFeature, PostRow, Project

IST = ZoneInfo("Asia/Kolkata")


def write_features(session: Session, post: PostRow) -> PostFeature:
    existing = session.get(PostFeature, post.id)
    row = existing or PostFeature(post_id=post.id)
    caption = post.caption or post.captions or {}
    text = ""
    if isinstance(caption, dict):
        text = str(caption.get("caption") or caption.get("text") or caption.get("title") or "")
        row.hook_type = str(caption.get("hook_type") or "") or None
        duration = caption.get("duration_s")
        row.duration_s = float(duration) if isinstance(duration, (int, float, str)) else None
    row.format = post.format
    row.caption_len = len(text)
    row.hashtags = text.count("#")
    when = post.scheduled_at or datetime.now(IST)
    if when.tzinfo is None:
        when = when.replace(tzinfo=IST)
    local = when.astimezone(IST)
    row.weekday = local.weekday()
    row.hour = local.hour
    if post.asset_id:
        asset = session.get(Asset, post.asset_id)
        if asset is not None:
            project = session.get(Project, asset.project_id)
            if project is not None:
                row.pillar = project.pillar
            doc_hook = None
            row.hook_type = row.hook_type or doc_hook
    session.add(row)
    session.flush()
    return row
