"""Unify project revisions, job history, delivery snapshots, and metric kinds.

Revision ID: 0005_project_contracts
Revises: 0004_draft_operations
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision: str = "0005_project_contracts"
down_revision: str | None = "0004_draft_operations"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("sources", sa.Column("status", sa.String(32), server_default="success"))
    op.add_column("sources", sa.Column("retrieved_at", sa.DateTime(timezone=True)))

    op.add_column("asset_versions", sa.Column("source_run_id", sa.String(64)))
    op.add_column("asset_versions", sa.Column("parent_version_id", sa.String(26)))
    op.add_column("asset_versions", sa.Column("operation_key", sa.String(128)))
    op.add_column("asset_versions", sa.Column("approved", sa.Boolean(), server_default=sa.false()))
    op.add_column("asset_versions", sa.Column("approved_at", sa.DateTime(timezone=True)))
    op.add_column("asset_versions", sa.Column("manifest", JSONB))
    op.create_index("ix_asset_versions_source_run_id", "asset_versions", ["source_run_id"])

    # Keep the earliest row when legacy duplicates exist; record the rest for review.
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS migration_reports (
            id VARCHAR(26) PRIMARY KEY,
            kind VARCHAR(64) NOT NULL,
            payload JSONB NOT NULL,
            created_at TIMESTAMPTZ DEFAULT now()
        )
        """
    )
    op.execute(
        """
        INSERT INTO migration_reports (id, kind, payload)
        SELECT left(md5(asset_id || ':' || version::text), 26),
               'duplicate_asset_version',
               jsonb_build_object('asset_id', asset_id, 'version', version, 'ids', jsonb_agg(id))
        FROM asset_versions
        GROUP BY asset_id, version
        HAVING count(*) > 1
        """
    )
    op.execute(
        """
        DELETE FROM asset_versions a
        USING asset_versions b
        WHERE a.asset_id = b.asset_id
          AND a.version = b.version
          AND a.id > b.id
        """
    )
    op.create_unique_constraint(
        "uq_asset_versions_asset_version", "asset_versions", ["asset_id", "version"]
    )
    op.create_unique_constraint(
        "uq_asset_versions_operation_key", "asset_versions", ["operation_key"]
    )

    op.add_column("jobs", sa.Column("operation_key", sa.String(128)))
    op.add_column("jobs", sa.Column("attempt", sa.Integer(), server_default="0", nullable=False))
    op.create_unique_constraint("uq_jobs_operation_key", "jobs", ["operation_key"])
    op.create_table(
        "job_events",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("job_id", sa.String(26), sa.ForeignKey("jobs.id"), nullable=False),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("progress", sa.Float(), nullable=False, server_default="0"),
        sa.Column("error", sa.Text()),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_job_events_job_id", "job_events", ["job_id"])

    op.add_column("posts", sa.Column("snapshot", JSONB))
    op.add_column("posts", sa.Column("mode", sa.String(16), server_default="dry_run"))
    op.add_column("posts", sa.Column("timezone", sa.String(64), server_default="Asia/Kolkata"))
    op.add_column("posts", sa.Column("account_id", sa.String(64)))
    op.add_column("posts", sa.Column("claimed_at", sa.DateTime(timezone=True)))
    op.add_column("posts", sa.Column("outcome", sa.String(32)))

    op.add_column("comments", sa.Column("account_id", sa.String(64)))
    op.add_column("comments", sa.Column("owner_post_id", sa.String(64)))
    op.add_column("post_metrics", sa.Column("kind", sa.String(16), server_default="cumulative"))

    # Unambiguous project links only. Leave unmatched legacy runs readable.
    op.execute(
        """
        UPDATE runs SET project_id = projects.id
        FROM projects
        WHERE runs.project_id IS NULL
          AND projects.id = (runs.brief ->> 'project_id')
        """
    )
    op.execute(
        """
        INSERT INTO migration_reports (id, kind, payload)
        SELECT left(md5('unlinked:' || id), 26),
               'unlinked_legacy_run',
               jsonb_build_object('run_id', id, 'topic', topic)
        FROM runs
        WHERE project_id IS NULL
        """
    )


def downgrade() -> None:
    op.drop_column("post_metrics", "kind")
    op.drop_column("comments", "owner_post_id")
    op.drop_column("comments", "account_id")
    op.drop_column("posts", "outcome")
    op.drop_column("posts", "claimed_at")
    op.drop_column("posts", "account_id")
    op.drop_column("posts", "timezone")
    op.drop_column("posts", "mode")
    op.drop_column("posts", "snapshot")
    op.drop_index("ix_job_events_job_id", table_name="job_events")
    op.drop_table("job_events")
    op.drop_constraint("uq_jobs_operation_key", "jobs", type_="unique")
    op.drop_column("jobs", "attempt")
    op.drop_column("jobs", "operation_key")
    op.drop_constraint("uq_asset_versions_operation_key", "asset_versions", type_="unique")
    op.drop_constraint("uq_asset_versions_asset_version", "asset_versions", type_="unique")
    op.drop_index("ix_asset_versions_source_run_id", table_name="asset_versions")
    op.drop_column("asset_versions", "manifest")
    op.drop_column("asset_versions", "approved_at")
    op.drop_column("asset_versions", "approved")
    op.drop_column("asset_versions", "operation_key")
    op.drop_column("asset_versions", "parent_version_id")
    op.drop_column("asset_versions", "source_run_id")
    op.drop_column("sources", "retrieved_at")
    op.drop_column("sources", "status")
    op.drop_table("migration_reports")
