"""Studio foundation tables, pgvector, and column extensions.

Revision ID: 0002_studio
Revises: 0001_m6_pipeline
Create Date: 2026-12-19
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from pgvector.sqlalchemy import Vector
from sqlalchemy.dialects.postgresql import ARRAY, JSONB

revision: str = "0002_studio"
down_revision: str | None = "0001_m6_pipeline"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TS = sa.DateTime(timezone=True)


def _timestamps() -> list[sa.Column[object]]:
    return [
        sa.Column("created_at", TS, server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", TS, server_default=sa.func.now(), nullable=False),
    ]


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")

    op.add_column("runs", sa.Column("project_id", sa.String(26), nullable=True))
    op.create_index("ix_runs_project_id", "runs", ["project_id"])
    op.add_column(
        "sources",
        sa.Column("source_type", sa.String(32), nullable=False, server_default="web"),
    )
    op.add_column("sources", sa.Column("engagement", JSONB, nullable=True))
    op.add_column("posts", sa.Column("asset_id", sa.String(26), nullable=True))
    op.add_column("posts", sa.Column("asset_version", sa.Integer(), nullable=True))
    op.add_column("posts", sa.Column("format", sa.String(32), nullable=True))
    op.add_column("posts", sa.Column("caption", JSONB, nullable=True))
    op.add_column("posts", sa.Column("attempts", sa.Integer(), nullable=False, server_default="0"))
    op.add_column("posts", sa.Column("external_ids", JSONB, nullable=True))
    op.create_index("ix_posts_asset_id", "posts", ["asset_id"])

    op.create_table(
        "brand_kits",
        sa.Column("id", sa.String(26), primary_key=True),
        sa.Column("name", sa.String(128), nullable=False, server_default="Gopinath"),
        sa.Column("handle", sa.String(64), nullable=False, server_default="@gopinath"),
        sa.Column("mark", sa.String(8), nullable=False, server_default="G/"),
        sa.Column("colors", JSONB, nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("fonts", JSONB, nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("logo_path", sa.Text(), nullable=True),
        sa.Column("caption_style", sa.String(32), nullable=False, server_default="karaoke"),
        sa.Column("watermark", JSONB, nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("intro", JSONB, nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("outro", JSONB, nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("pillars", JSONB, nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("active", sa.Boolean(), nullable=False, server_default=sa.true()),
        *_timestamps(),
    )

    op.create_table(
        "ideas",
        sa.Column("id", sa.String(26), primary_key=True),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False, server_default=""),
        sa.Column("pillar", sa.String(32), nullable=True),
        sa.Column("status", sa.String(32), nullable=False, server_default="new"),
        sa.Column("score", JSONB, nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("sources", JSONB, nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("kind", sa.String(32), nullable=False, server_default="manual"),
        sa.Column("embedding", Vector(384), nullable=True),
        sa.Column("detected_at", TS, nullable=True),
        sa.Column("position", sa.Integer(), nullable=False, server_default="0"),
        *_timestamps(),
    )
    op.create_index("ix_ideas_status", "ideas", ["status"])

    op.create_table(
        "projects",
        sa.Column("id", sa.String(26), primary_key=True),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("pillar", sa.String(32), nullable=True),
        sa.Column("idea_id", sa.String(26), sa.ForeignKey("ideas.id"), nullable=True),
        sa.Column("status", sa.String(32), nullable=False, server_default="draft"),
        sa.Column("series_id", sa.String(26), nullable=True),
        sa.Column("brief", JSONB, nullable=False, server_default=sa.text("'{}'::jsonb")),
        *_timestamps(),
    )
    op.create_index("ix_projects_status", "projects", ["status"])
    op.create_foreign_key("fk_runs_project_id", "runs", "projects", ["project_id"], ["id"])

    op.create_table(
        "templates",
        sa.Column("id", sa.String(26), primary_key=True),
        sa.Column("kind", sa.String(32), nullable=False),
        sa.Column("name", sa.String(128), nullable=False),
        sa.Column("spec", JSONB, nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("preview_path", sa.Text(), nullable=True),
        sa.Column("brand_kit_id", sa.String(26), sa.ForeignKey("brand_kits.id"), nullable=True),
        *_timestamps(),
    )
    op.create_index("ix_templates_kind", "templates", ["kind"])

    op.create_table(
        "trend_items",
        sa.Column("id", sa.String(26), primary_key=True),
        sa.Column("source_type", sa.String(32), nullable=False),
        sa.Column("external_id", sa.String(255), nullable=False, server_default=""),
        sa.Column("url", sa.Text(), nullable=False),
        sa.Column("title", sa.Text(), nullable=False, server_default=""),
        sa.Column("text", sa.Text(), nullable=False, server_default=""),
        sa.Column("author", sa.String(255), nullable=True),
        sa.Column("published_at", TS, nullable=True),
        sa.Column("engagement", JSONB, nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("pillar_guess", sa.String(32), nullable=True),
        sa.Column("embedding", Vector(384), nullable=True),
        sa.Column("idea_id", sa.String(26), sa.ForeignKey("ideas.id"), nullable=True),
        sa.Column("seen_at", TS, nullable=True),
        *_timestamps(),
        sa.UniqueConstraint("url", name="uq_trend_items_url"),
    )
    op.create_index("ix_trend_items_source_type", "trend_items", ["source_type"])

    op.create_table(
        "source_docs",
        sa.Column("id", sa.String(26), primary_key=True),
        sa.Column("run_id", sa.String(64), nullable=False),
        sa.Column("source_type", sa.String(32), nullable=False, server_default="web"),
        sa.Column("url", sa.Text(), nullable=False),
        sa.Column("title", sa.Text(), nullable=False, server_default=""),
        sa.Column("author", sa.String(255), nullable=True),
        sa.Column("published_at", TS, nullable=True),
        sa.Column("engagement", JSONB, nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("text", sa.Text(), nullable=False, server_default=""),
        sa.Column("raw", JSONB, nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("score", sa.Float(), nullable=False, server_default="0"),
        *_timestamps(),
    )
    op.create_index("ix_source_docs_run_id", "source_docs", ["run_id"])

    op.create_table(
        "assets",
        sa.Column("id", sa.String(26), primary_key=True),
        sa.Column("project_id", sa.String(26), sa.ForeignKey("projects.id"), nullable=False),
        sa.Column("kind", sa.String(32), nullable=False),
        sa.Column("status", sa.String(32), nullable=False, server_default="draft"),
        sa.Column("current_version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("title", sa.Text(), nullable=False, server_default=""),
        *_timestamps(),
    )
    op.create_index("ix_assets_project_id", "assets", ["project_id"])
    op.create_index("ix_assets_kind", "assets", ["kind"])
    op.create_foreign_key("fk_posts_asset_id", "posts", "assets", ["asset_id"], ["id"])

    op.create_table(
        "asset_versions",
        sa.Column("id", sa.String(26), primary_key=True),
        sa.Column("asset_id", sa.String(26), sa.ForeignKey("assets.id"), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("doc", JSONB, nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("files", JSONB, nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("critic", JSONB, nullable=True),
        sa.Column("validation", JSONB, nullable=True),
        sa.Column("created_by", sa.String(16), nullable=False, server_default="agent"),
        *_timestamps(),
    )
    op.create_index("ix_asset_versions_asset_id", "asset_versions", ["asset_id"])

    op.create_table(
        "media",
        sa.Column("id", sa.String(26), primary_key=True),
        sa.Column("kind", sa.String(16), nullable=False),
        sa.Column("filename", sa.Text(), nullable=False),
        sa.Column("path", sa.Text(), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("probe", JSONB, nullable=True),
        sa.Column("proxy_path", sa.Text(), nullable=True),
        sa.Column("transcript", JSONB, nullable=True),
        sa.Column("faces_path", sa.Text(), nullable=True),
        sa.Column("duration_s", sa.Float(), nullable=True),
        sa.Column("tags", ARRAY(sa.Text()), nullable=True),
        sa.Column("embedding", Vector(384), nullable=True),
        *_timestamps(),
    )
    op.create_index("ix_media_kind", "media", ["kind"])

    op.create_table(
        "edits",
        sa.Column("id", sa.String(26), primary_key=True),
        sa.Column("media_id", sa.String(26), sa.ForeignKey("media.id"), nullable=False),
        sa.Column("asset_id", sa.String(26), sa.ForeignKey("assets.id"), nullable=True),
        sa.Column("edl", JSONB, nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("crop_plan", JSONB, nullable=True),
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("output_path", sa.Text(), nullable=True),
        sa.Column("status", sa.String(32), nullable=False, server_default="draft"),
        *_timestamps(),
    )
    op.create_index("ix_edits_media_id", "edits", ["media_id"])

    op.create_table(
        "voice_profiles",
        sa.Column("id", sa.String(26), primary_key=True),
        sa.Column("name", sa.String(128), nullable=False),
        sa.Column("engine", sa.String(32), nullable=False, server_default="kokoro"),
        sa.Column("base_voice", sa.String(64), nullable=True),
        sa.Column("default_emotion", sa.String(32), nullable=False, server_default="neutral"),
        sa.Column("emotion_params", JSONB, nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("lexicon", JSONB, nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("consent", JSONB, nullable=True),
        sa.Column("is_default", sa.Boolean(), nullable=False, server_default=sa.false()),
        *_timestamps(),
    )

    op.create_table(
        "voice_samples",
        sa.Column("id", sa.String(26), primary_key=True),
        sa.Column("profile_id", sa.String(26), sa.ForeignKey("voice_profiles.id"), nullable=False),
        sa.Column("emotion", sa.String(32), nullable=False, server_default="neutral"),
        sa.Column("path", sa.Text(), nullable=False),
        sa.Column("duration_s", sa.Float(), nullable=True),
        sa.Column("snr_db", sa.Float(), nullable=True),
        sa.Column("peak_dbfs", sa.Float(), nullable=True),
        sa.Column("transcript", sa.Text(), nullable=True),
        sa.Column("prompt_text", sa.Text(), nullable=True),
        sa.Column("qa", JSONB, nullable=True),
        sa.Column("embedding", Vector(192), nullable=True),
        *_timestamps(),
    )
    op.create_index("ix_voice_samples_profile_id", "voice_samples", ["profile_id"])

    op.create_table(
        "platform_accounts",
        sa.Column("id", sa.String(26), primary_key=True),
        sa.Column("platform", sa.String(32), nullable=False),
        sa.Column("account_id", sa.String(128), nullable=False, server_default=""),
        sa.Column("display_name", sa.String(255), nullable=False, server_default=""),
        sa.Column("scopes", ARRAY(sa.Text()), nullable=True),
        sa.Column("token_enc", sa.Text(), nullable=True),
        sa.Column("refresh_enc", sa.Text(), nullable=True),
        sa.Column("expires_at", TS, nullable=True),
        sa.Column("meta", JSONB, nullable=False, server_default=sa.text("'{}'::jsonb")),
        *_timestamps(),
    )
    op.create_index("ix_platform_accounts_platform", "platform_accounts", ["platform"])

    op.create_table(
        "post_metrics",
        sa.Column("id", sa.String(26), primary_key=True),
        sa.Column("post_id", sa.String(64), sa.ForeignKey("posts.id"), nullable=False),
        sa.Column("ts", TS, server_default=sa.func.now(), nullable=False),
        sa.Column("views", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("reach", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("likes", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("comments", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("shares", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("saves", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("avg_view_s", sa.Float(), nullable=True),
        sa.Column("watch_time_s", sa.Float(), nullable=True),
        sa.Column("retention", JSONB, nullable=True),
        sa.Column("raw", JSONB, nullable=True),
        *_timestamps(),
    )
    op.create_index("ix_post_metrics_post_id", "post_metrics", ["post_id"])

    op.create_table(
        "post_features",
        sa.Column("post_id", sa.String(64), sa.ForeignKey("posts.id"), primary_key=True),
        sa.Column("hook_type", sa.String(64), nullable=True),
        sa.Column("pillar", sa.String(32), nullable=True),
        sa.Column("format", sa.String(32), nullable=True),
        sa.Column("duration_s", sa.Float(), nullable=True),
        sa.Column("weekday", sa.Integer(), nullable=True),
        sa.Column("hour", sa.Integer(), nullable=True),
        sa.Column("caption_len", sa.Integer(), nullable=True),
        sa.Column("hashtags", sa.Integer(), nullable=True),
        *_timestamps(),
    )

    op.create_table(
        "comments",
        sa.Column("id", sa.String(26), primary_key=True),
        sa.Column("platform", sa.String(32), nullable=False),
        sa.Column("post_id", sa.String(64), sa.ForeignKey("posts.id"), nullable=True),
        sa.Column("external_id", sa.String(255), nullable=False),
        sa.Column("parent_external_id", sa.String(255), nullable=True),
        sa.Column("author", sa.String(255), nullable=False, server_default=""),
        sa.Column("text", sa.Text(), nullable=False, server_default=""),
        sa.Column("ts", TS, nullable=True),
        sa.Column("like_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("reply_draft", sa.Text(), nullable=True),
        sa.Column("reply_status", sa.String(32), nullable=False, server_default="none"),
        sa.Column("sent_external_id", sa.String(255), nullable=True),
        *_timestamps(),
        sa.UniqueConstraint("external_id", name="uq_comments_external_id"),
    )
    op.create_index("ix_comments_platform", "comments", ["platform"])

    op.create_table(
        "kb_documents",
        sa.Column("id", sa.String(26), primary_key=True),
        sa.Column("kind", sa.String(16), nullable=False, server_default="file"),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("source", sa.Text(), nullable=False, server_default=""),
        sa.Column("path", sa.Text(), nullable=True),
        sa.Column("meta", JSONB, nullable=False, server_default=sa.text("'{}'::jsonb")),
        *_timestamps(),
    )

    op.create_table(
        "kb_chunks",
        sa.Column("id", sa.String(26), primary_key=True),
        sa.Column("doc_id", sa.String(26), sa.ForeignKey("kb_documents.id"), nullable=False),
        sa.Column("ord", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("embedding", Vector(384), nullable=True),
        *_timestamps(),
    )
    op.create_index("ix_kb_chunks_doc_id", "kb_chunks", ["doc_id"])
    op.execute(
        "CREATE INDEX ix_kb_chunks_embedding ON kb_chunks "
        "USING ivfflat (embedding vector_cosine_ops) WITH (lists = 100)"
    )

    op.create_table(
        "persona",
        sa.Column("id", sa.String(26), primary_key=True),
        sa.Column("tone", sa.Text(), nullable=False, server_default=""),
        sa.Column("audience", sa.Text(), nullable=False, server_default=""),
        sa.Column("do", JSONB, nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("dont", JSONB, nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("banned_phrases", JSONB, nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("sample_posts", JSONB, nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("signature_cta", sa.Text(), nullable=False, server_default=""),
        *_timestamps(),
    )

    op.create_table(
        "jobs",
        sa.Column("id", sa.String(26), primary_key=True),
        sa.Column("kind", sa.String(64), nullable=False),
        sa.Column("status", sa.String(32), nullable=False, server_default="queued"),
        sa.Column("progress", sa.Float(), nullable=False, server_default="0"),
        sa.Column("payload", JSONB, nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("result", JSONB, nullable=True),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("parent_id", sa.String(26), nullable=True),
        sa.Column("started_at", TS, nullable=True),
        sa.Column("finished_at", TS, nullable=True),
        *_timestamps(),
    )
    op.create_index("ix_jobs_kind", "jobs", ["kind"])
    op.create_index("ix_jobs_status", "jobs", ["status"])

    op.create_table(
        "browser_sessions",
        sa.Column("site", sa.String(32), primary_key=True),
        sa.Column("logged_in", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("account_label", sa.String(255), nullable=True),
        sa.Column("checked_at", TS, nullable=True),
        *_timestamps(),
    )

    op.create_table(
        "browser_audit",
        sa.Column("id", sa.String(26), primary_key=True),
        sa.Column("site", sa.String(32), nullable=False),
        sa.Column("action", sa.String(64), nullable=False),
        sa.Column("url", sa.Text(), nullable=False, server_default=""),
        sa.Column("ok", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("ms", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("ts", TS, server_default=sa.func.now(), nullable=False),
        *_timestamps(),
    )
    op.create_index("ix_browser_audit_site", "browser_audit", ["site"])

    op.create_table(
        "notifications",
        sa.Column("id", sa.String(26), primary_key=True),
        sa.Column("level", sa.String(16), nullable=False, server_default="info"),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("body", sa.Text(), nullable=False, server_default=""),
        sa.Column("link", sa.Text(), nullable=True),
        sa.Column("read", sa.Boolean(), nullable=False, server_default=sa.false()),
        *_timestamps(),
    )


def downgrade() -> None:
    op.drop_table("notifications")
    op.drop_table("browser_audit")
    op.drop_table("browser_sessions")
    op.drop_table("jobs")
    op.drop_table("persona")
    op.execute("DROP INDEX IF EXISTS ix_kb_chunks_embedding")
    op.drop_table("kb_chunks")
    op.drop_table("kb_documents")
    op.drop_table("comments")
    op.drop_table("post_features")
    op.drop_table("post_metrics")
    op.drop_table("platform_accounts")
    op.drop_table("voice_samples")
    op.drop_table("voice_profiles")
    op.drop_table("edits")
    op.drop_table("media")
    op.drop_table("asset_versions")
    op.drop_constraint("fk_posts_asset_id", "posts", type_="foreignkey")
    op.drop_table("assets")
    op.drop_table("source_docs")
    op.drop_table("trend_items")
    op.drop_table("templates")
    op.drop_constraint("fk_runs_project_id", "runs", type_="foreignkey")
    op.drop_table("projects")
    op.drop_table("ideas")
    op.drop_table("brand_kits")
    op.drop_index("ix_posts_asset_id", table_name="posts")
    op.drop_column("posts", "external_ids")
    op.drop_column("posts", "attempts")
    op.drop_column("posts", "caption")
    op.drop_column("posts", "format")
    op.drop_column("posts", "asset_version")
    op.drop_column("posts", "asset_id")
    op.drop_column("sources", "engagement")
    op.drop_column("sources", "source_type")
    op.drop_index("ix_runs_project_id", table_name="runs")
    op.drop_column("runs", "project_id")
