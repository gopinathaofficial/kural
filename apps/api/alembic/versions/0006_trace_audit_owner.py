"""Add traces, the add-only audit history, sign-in, and the embedder of each knowledge chunk.

Revision ID: 0006_trace_audit_owner
Revises: 0005_project_contracts
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision: str = "0006_trace_audit_owner"
down_revision: str | None = "0005_project_contracts"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "trace_spans",
        sa.Column("span_id", sa.String(16), primary_key=True),
        sa.Column("trace_id", sa.String(32), nullable=False, index=True),
        sa.Column("parent_id", sa.String(16)),
        sa.Column("service", sa.String(32), nullable=False),
        sa.Column("kind", sa.String(32), nullable=False),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("actor", sa.String(64), nullable=False),
        sa.Column("run_id", sa.String(64), index=True),
        sa.Column("status", sa.String(16), nullable=False, server_default="ok"),
        sa.Column("error", sa.Text()),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False, index=True),
        sa.Column("ms", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("attrs", JSONB, nullable=False, server_default="{}"),
    )
    op.create_table(
        "audit_events",
        sa.Column("id", sa.String(26), primary_key=True),
        sa.Column("at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now(),
                  index=True),
        sa.Column("trace_id", sa.String(32), index=True),
        sa.Column("actor", sa.String(64), nullable=False),
        sa.Column("action", sa.String(200), nullable=False, index=True),
        sa.Column("target", sa.String(500), nullable=False, server_default=""),
        sa.Column("outcome", sa.String(32), nullable=False, server_default="ok"),
        sa.Column("detail", JSONB, nullable=False, server_default="{}"),
    )
    op.execute(
        """
        CREATE FUNCTION audit_is_add_only() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN RAISE EXCEPTION 'audit_events is add-only'; END $$
        """
    )
    op.execute(
        "CREATE TRIGGER audit_add_only BEFORE UPDATE OR DELETE OR TRUNCATE ON audit_events "
        "FOR EACH STATEMENT EXECUTE FUNCTION audit_is_add_only()"
    )
    op.create_table(
        "owner",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("password_hash", sa.Text(), nullable=False),
        sa.Column("session_secret", sa.String(64), nullable=False),
        sa.CheckConstraint("id = 1", name="one_owner"),
    )
    op.add_column(
        "kb_chunks",
        sa.Column("embedder", sa.String(64), nullable=False, server_default="keyword"),
    )

    # Each GPU call used to leave a second record that said "running" forever.
    op.execute(
        "UPDATE jobs SET status = 'cancelled', finished_at = now() "
        "WHERE kind LIKE 'gpu.%' AND status = 'running' AND created_at < now() - interval '1 hour'"
    )


def downgrade() -> None:
    op.drop_column("kb_chunks", "embedder")
    op.drop_table("owner")
    op.execute("DROP TRIGGER audit_add_only ON audit_events")
    op.drop_table("audit_events")
    op.execute("DROP FUNCTION audit_is_add_only()")
    op.drop_table("trace_spans")
