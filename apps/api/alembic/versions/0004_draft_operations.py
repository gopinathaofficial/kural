"""Bind creation retries to a run and explicit render requests to a script version."""

import sqlalchemy as sa
from alembic import op

revision = "0004_draft_operations"
down_revision = "0003_copilot"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Old rows remain readable. In particular never infer consent from old approval flags.
    op.add_column("runs", sa.Column("creation_key", sa.String(128)))
    op.add_column("runs", sa.Column("creation_hash", sa.String(64)))
    op.add_column("runs", sa.Column("research_job_id", sa.String(26)))
    op.create_unique_constraint("uq_runs_creation_key", "runs", ["creation_key"])
    op.create_unique_constraint("uq_runs_research_job", "runs", ["research_job_id"])
    op.create_foreign_key("fk_runs_research_job", "runs", "jobs", ["research_job_id"], ["id"])
    op.add_column("scripts", sa.Column("reviewed_version", sa.Integer()))
    op.add_column("renders", sa.Column("reviewed_version", sa.Integer()))


def downgrade() -> None:
    op.drop_column("renders", "reviewed_version")
    op.drop_column("scripts", "reviewed_version")
    op.drop_constraint("fk_runs_research_job", "runs", type_="foreignkey")
    op.drop_constraint("uq_runs_research_job", "runs", type_="unique")
    op.drop_constraint("uq_runs_creation_key", "runs", type_="unique")
    op.drop_column("runs", "research_job_id")
    op.drop_column("runs", "creation_hash")
    op.drop_column("runs", "creation_key")
