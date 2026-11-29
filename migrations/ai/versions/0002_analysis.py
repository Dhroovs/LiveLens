"""Store versioned analysis reports without changing prediction tables."""

import sqlalchemy as sa
from alembic import op

revision = "0002_ai"
down_revision = "0001_ai"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "ai_analysis_runs",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("kind", sa.String(24), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("result", sa.JSON, nullable=False),
    )
    op.create_index("ix_ai_analysis_kind", "ai_analysis_runs", ["kind", "created_at"])


def downgrade():
    raise RuntimeError("Restore a backup to revert this warehouse schema")
