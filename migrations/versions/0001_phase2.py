"""Freeze the Phase 2 dimensional and operational tables."""

import sqlalchemy as sa
from alembic import op

revision = "0001_phase2"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "dim_date", sa.Column("day", sa.Date(), nullable=False), sa.PrimaryKeyConstraint("day")
    )
    op.create_table(
        "dim_source",
        sa.Column("source", sa.String(length=32), nullable=False),
        sa.PrimaryKeyConstraint("source"),
    )
    op.create_table(
        "dim_topic",
        sa.Column("topic", sa.String(length=255), nullable=False),
        sa.PrimaryKeyConstraint("topic"),
    )
    op.create_table(
        "fact_event_volume_windows",
        sa.Column("stream_id", sa.String(length=64), nullable=False),
        sa.Column("window_kind", sa.String(length=16), nullable=False),
        sa.Column("dimension", sa.String(length=16), nullable=False),
        sa.Column("label", sa.String(length=255), nullable=False),
        sa.Column("window_start", sa.DateTime(timezone=True), nullable=False),
        sa.Column("window_end", sa.DateTime(timezone=True), nullable=False),
        sa.Column("event_count", sa.BigInteger(), nullable=False),
        sa.PrimaryKeyConstraint("stream_id", "window_kind", "dimension", "label", "window_start"),
    )
    op.create_table(
        "pipeline_processing_runs",
        sa.Column("batch_key", sa.String(length=64), nullable=False),
        sa.Column("stream_id", sa.String(length=64), nullable=False),
        sa.Column("batch_id", sa.BigInteger(), nullable=False),
        sa.Column("input_count", sa.Integer(), nullable=False),
        sa.Column("accepted_count", sa.Integer(), nullable=False),
        sa.Column("duplicate_count", sa.Integer(), nullable=False),
        sa.Column("rejected_count", sa.Integer(), nullable=False),
        sa.Column("warehouse_ms", sa.Float(), nullable=True),
        sa.Column("silver_ms", sa.Float(), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("batch_key"),
    )
    op.create_table(
        "fact_events",
        sa.Column("event_id", sa.String(length=64), nullable=False),
        sa.Column("source", sa.String(length=32), nullable=False),
        sa.Column("event_day", sa.Date(), nullable=False),
        sa.Column("source_record_id", sa.String(length=1024), nullable=False),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("ingested_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("processed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("event_time", sa.DateTime(timezone=True), nullable=False),
        sa.Column("internal_latency_ms", sa.Float(), nullable=False),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("is_synthetic", sa.Boolean(), nullable=False),
        sa.Column("batch_key", sa.String(length=64), nullable=False),
        sa.Column("body", sa.JSON(), nullable=False),
        sa.ForeignKeyConstraint(
            ["batch_key"],
            ["pipeline_processing_runs.batch_key"],
        ),
        sa.ForeignKeyConstraint(
            ["event_day"],
            ["dim_date.day"],
        ),
        sa.ForeignKeyConstraint(
            ["source"],
            ["dim_source.source"],
        ),
        sa.PrimaryKeyConstraint("event_id"),
        sa.UniqueConstraint("source", "source_record_id", name="uq_fact_source_record"),
    )
    op.create_index("ix_events_batch", "fact_events", ["batch_key"], unique=False)
    op.create_index("ix_events_ingested", "fact_events", ["ingested_at"], unique=False)
    op.create_index("ix_events_published", "fact_events", ["published_at"], unique=False)
    op.create_index("ix_events_source_time", "fact_events", ["source", "event_time"], unique=False)
    op.create_table(
        "pipeline_error_events",
        sa.Column("failure_id", sa.String(length=64), nullable=False),
        sa.Column("category", sa.String(length=64), nullable=False),
        sa.Column("body", sa.JSON(), nullable=False),
        sa.Column("batch_key", sa.String(length=64), nullable=False),
        sa.ForeignKeyConstraint(
            ["batch_key"],
            ["pipeline_processing_runs.batch_key"],
        ),
        sa.PrimaryKeyConstraint("failure_id"),
    )
    op.create_index("ix_errors_batch", "pipeline_error_events", ["batch_key"], unique=False)
    op.create_table(
        "pipeline_receipts",
        sa.Column("kafka_topic", sa.String(length=255), nullable=False),
        sa.Column("kafka_partition", sa.Integer(), nullable=False),
        sa.Column("kafka_offset", sa.BigInteger(), nullable=False),
        sa.Column("event_id", sa.String(length=64), nullable=True),
        sa.Column("run_id", sa.String(length=128), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("batch_key", sa.String(length=64), nullable=False),
        sa.ForeignKeyConstraint(
            ["batch_key"],
            ["pipeline_processing_runs.batch_key"],
        ),
        sa.PrimaryKeyConstraint("kafka_topic", "kafka_partition", "kafka_offset"),
    )
    op.create_index("ix_receipts_event", "pipeline_receipts", ["event_id"], unique=False)
    op.create_index("ix_receipts_run", "pipeline_receipts", ["run_id"], unique=False)
    op.create_table(
        "bridge_event_topics",
        sa.Column("event_id", sa.String(length=64), nullable=False),
        sa.Column("topic", sa.String(length=255), nullable=False),
        sa.ForeignKeyConstraint(
            ["event_id"],
            ["fact_events.event_id"],
        ),
        sa.ForeignKeyConstraint(
            ["topic"],
            ["dim_topic.topic"],
        ),
        sa.PrimaryKeyConstraint("event_id", "topic"),
    )
    op.create_index(
        "ix_bridge_topic_event", "bridge_event_topics", ["topic", "event_id"], unique=False
    )


def downgrade():
    raise RuntimeError("Restore a backup to revert this warehouse baseline")
