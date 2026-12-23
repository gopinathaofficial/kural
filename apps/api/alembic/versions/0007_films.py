"""Films made by Claude and Cursor, and everything they did along the way.

Revision ID: 0007_films
Revises: 0006_trace_audit_owner
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision: str = "0007_films"
down_revision: str | None = "0006_trace_audit_owner"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    now = sa.func.now()
    op.create_table(
        "films",
        sa.Column("id", sa.String(26), primary_key=True),
        sa.Column("topic", sa.Text(), nullable=False),
        sa.Column("stage", sa.String(24), nullable=False),
        sa.Column("status", sa.String(24), nullable=False),
        sa.Column("state", JSONB, nullable=False, server_default="{}"),
        sa.Column("trace_id", sa.String(32)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=now),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=now),
    )
    op.create_table(
        "film_events",
        sa.Column("film_id", sa.String(26), sa.ForeignKey("films.id", ondelete="CASCADE"),
                  primary_key=True),
        sa.Column("seq", sa.Integer(), primary_key=True),
        sa.Column("at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("who", sa.String(16), nullable=False),
        sa.Column("piece", sa.String(48)),
        sa.Column("kind", sa.String(16), nullable=False),
        sa.Column("text", sa.Text(), nullable=False, server_default=""),
        sa.Column("detail", JSONB, nullable=False, server_default="{}"),
    )


def downgrade() -> None:
    op.drop_table("film_events")
    op.drop_table("films")
