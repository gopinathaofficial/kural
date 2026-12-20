"""Run via stdin only inside the throwaway studio API container, before starting the API."""

import os
from datetime import UTC, datetime, timedelta
from pathlib import Path

from sqlalchemy import text

from kural.db import models as m
from kural.db.session import session_scope

if (os.getenv("KURAL_STUDIO_SCRATCH") != "1"
        or os.getenv("DATABASE_URL") != "postgresql+psycopg://kural:kural@postgres:5432/kural"):
    raise SystemExit("Scratch only")

now = datetime(2026, 12, 20, 4, 45, tzinfo=UTC)
a, b = "Why Redis evicts keys", "Why Redis expires keys"
records = [
    ("run-a", "project-a", a, "Eviction depends on memory policy."),
    ("run-b", "project-b", b, "A TTL sets an expiry deadline."),
    ("run-a-old", "project-a", a, "The previous test used allkeys-lru."),
    ("legacy", None, "Legacy queue retries", "The retry token is durable."),
    *[(f"extra-{i}", None, f"Worker snapshot {i}", f"Attempt {i}.") for i in range(1, 23)],
    ("last-match", None, "GitHub page two", "The repository uses a lock."),
]

with session_scope() as db:
    if db.scalar(text("select exists(select 1 from runs union all select 1 from projects "
                      "union all select 1 from ideas union all select 1 from platform_accounts)")):
        raise SystemExit("Refusing to seed a nonempty studio")
    for i, title in enumerate(["Deduplicate queue retries", "Compare cache policies", a]):
        db.add(m.Idea(id=f"idea-{i}", title=title, summary=f"Studio brief {i}", position=i,
                      created_at=now, updated_at=now))
    db.flush()
    for project, title in [("project-a", a), ("project-b", b)]:
        db.add(m.Project(id=project, title=title, pillar="databases",
                         idea_id="idea-2" if project == "project-a" else None,
                         brief={"topic": title, "formats": ["reel"]},
                         created_at=now, updated_at=now))
    db.flush()
    for i, (run, project, title, quote) in enumerate(records):
        when = now - timedelta(minutes=i)
        db.add(m.Run(id=run, project_id=project, topic=title, status="done",
                     thread_id=run, created_at=when))
        db.add(m.SourceRow(id=f"{run}:ref-{i}", run_id=run, title=f"Reference {i}",
                           url=f"https://example.invalid/{run}", domain="example.invalid",
                           excerpt=quote, fetched_at=when, score=0.95,
                           source_type="github" if run == "last-match" else "web"))
        db.add(m.ReportRow(run_id=run, report={
            "summary": quote,
            "key_facts": [{"id": f"claim-{i}", "claim": quote,
                       "source_ids": [f"ref-{i}"], "support": "supported"}],
        }))
    db.add(m.Job(id="failed-job", status="failed", kind="research",
                 payload={"project_id": "project-a", "run_id": "run-a-old"},
                 error="Synthetic timeout", created_at=now, updated_at=now))
    for suffix, title in [("a", a), ("b", b)]:
        asset = f"reel-{suffix}"
        quote = "Eviction depends on memory policy." if suffix == "a" else "A TTL sets an expiry deadline."
        db.add(m.Asset(id=asset, project_id=f"project-{suffix}", title=title, kind="reel",
                       current_version=2, created_at=now, updated_at=now))
        db.flush()
        for version in [1, 2]:
            # Isolated M2 drafts must satisfy renderer schema: hashtags and 5 scenes,
            # first title, last cta. Scene 2 stays "explanation" / "Policy vN" so
            # capture timings remain stable. This seed never writes production rows.
            doc = {
                "meta": {
                    "title": title, "brand": "Gopinath", "handle": "", "slug": asset,
                    "category": "Databases", "hashtags": ["#redis", "#databases"],
                    "voice": "am_michael", "speed": 1.1, "theme": "light",
                },
                "scenes": [
                    {"id": "hook", "type": "title", "headline": title, "narration": title,
                     "eyebrow": "Databases", "sub": quote},
                    {"id": "explanation", "type": "title", "headline": f"Policy v{version}",
                     "narration": f"Compare the deadline with the memory limit, take {version}.",
                     "eyebrow": "Databases"},
                    {"id": "mechanism", "type": "keypoint", "narration": quote,
                     "eyebrow": "Databases", "term": "Policy" if suffix == "a" else "Deadline",
                     "definition": quote},
                    {"id": "points", "type": "bullets",
                     "narration": "Keep the rule visible before the key disappears.",
                     "title": "What to check",
                     "items": [
                         {"label": "Limit", "text": quote},
                         {"label": "Signal", "text": "Read the stored policy before retrying."},
                     ]},
                    {"id": "close", "type": "cta",
                     "narration": "Follow for the next database note.",
                     "line1": "Redis notes", "line2": "Stay precise.", "follow": "Follow"},
                ],
            }
            db.add(m.ScriptRow(id=f"script-{suffix}-{version}", run_id=f"run-{suffix}",
                               version=version, reel_doc=doc))
            db.add(m.AssetVersion(id=f"{asset}-{version}", asset_id=asset, version=version,
                                  doc={"reel": doc}, created_at=now, updated_at=now))
    media = Path("/data/media/example.txt")
    media.parent.mkdir(parents=True)
    media.write_text("Offline reference\n")
    db.add(m.Media(id="example-media", kind="document", filename=media.name,
                   path=str(media.relative_to("/data")),
                   size_bytes=media.stat().st_size, created_at=now, updated_at=now))
