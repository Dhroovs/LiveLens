"""Create the versioned intelligence warehouse."""

import sqlalchemy as sa
from alembic import op

revision = "0001_ai"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "ai_batches",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("delivery_scope", sa.String(length=100), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "ai_model_versions",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("task", sa.String(length=32), nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("version", sa.String(length=100), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "ai_predictions",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("event_id", sa.String(length=64), nullable=False),
        sa.Column("model_id", sa.String(length=64), nullable=False),
        sa.Column("batch_id", sa.String(length=64), nullable=False),
        sa.Column("task", sa.String(length=32), nullable=False),
        sa.Column("label", sa.String(length=120), nullable=True),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=True),
        sa.Column("language", sa.String(length=16), nullable=False),
        sa.Column("source", sa.String(length=32), nullable=False),
        sa.Column("event_time", sa.DateTime(timezone=True), nullable=True),
        sa.Column("inferred_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("duration_ms", sa.Float(), nullable=True),
        sa.Column("body", sa.JSON(), nullable=False),
        sa.ForeignKeyConstraint(
            ["batch_id"],
            ["ai_batches.id"],
        ),
        sa.ForeignKeyConstraint(
            ["model_id"],
            ["ai_model_versions.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_ai_predictions_batch_id"), "ai_predictions", ["batch_id"], unique=False
    )
    op.create_index(
        op.f("ix_ai_predictions_event_id"), "ai_predictions", ["event_id"], unique=False
    )
    op.create_index(op.f("ix_ai_predictions_task"), "ai_predictions", ["task"], unique=False)
    op.create_table(
        "ai_feedback",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("prediction_id", sa.String(length=64), nullable=False),
        sa.Column("correction", sa.String(length=120), nullable=False),
        sa.Column("note", sa.String(length=500), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["prediction_id"],
            ["ai_predictions.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_ai_feedback_prediction_id"), "ai_feedback", ["prediction_id"], unique=False
    )


def downgrade():
    raise RuntimeError("Restore a backup to revert this warehouse schema")
