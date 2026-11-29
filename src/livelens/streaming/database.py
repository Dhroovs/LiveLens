"""Transactional event, lineage, batch and window persistence."""

from contextlib import contextmanager
from hashlib import sha256
from time import sleep

import sqlalchemy as sa
from alembic import command
from alembic.config import Config
from sqlalchemy.dialects import postgresql, sqlite
from sqlalchemy.exc import OperationalError

metadata = sa.MetaData()
source = sa.Table("dim_source", metadata, sa.Column("source", sa.String(32), primary_key=True))
topic = sa.Table("dim_topic", metadata, sa.Column("topic", sa.String(255), primary_key=True))
date = sa.Table("dim_date", metadata, sa.Column("day", sa.Date, primary_key=True))
runs = sa.Table(
    "pipeline_processing_runs",
    metadata,
    sa.Column("batch_key", sa.String(64), primary_key=True),
    sa.Column("stream_id", sa.String(64), nullable=False),
    sa.Column("batch_id", sa.BigInteger, nullable=False),
    sa.Column("input_count", sa.Integer, nullable=False),
    sa.Column("accepted_count", sa.Integer, nullable=False),
    sa.Column("duplicate_count", sa.Integer, nullable=False),
    sa.Column("rejected_count", sa.Integer, nullable=False),
    sa.Column("warehouse_ms", sa.Float),
    sa.Column("silver_ms", sa.Float),
    sa.Column("completed_at", sa.DateTime(timezone=True)),
)
events = sa.Table(
    "fact_events",
    metadata,
    sa.Column("event_id", sa.String(64), primary_key=True),
    sa.Column("source", sa.ForeignKey("dim_source.source"), nullable=False),
    sa.Column("event_day", sa.ForeignKey("dim_date.day"), nullable=False),
    sa.Column("source_record_id", sa.String(1024), nullable=False),
    sa.Column("published_at", sa.DateTime(timezone=True)),
    sa.Column("ingested_at", sa.DateTime(timezone=True), nullable=False),
    sa.Column("processed_at", sa.DateTime(timezone=True), nullable=False),
    sa.Column("event_time", sa.DateTime(timezone=True), nullable=False),
    sa.Column("internal_latency_ms", sa.Float, nullable=False),
    sa.Column("title", sa.Text, nullable=False),
    sa.Column("is_synthetic", sa.Boolean, nullable=False),
    sa.Column("batch_key", sa.ForeignKey("pipeline_processing_runs.batch_key"), nullable=False),
    sa.Column("body", sa.JSON, nullable=False),
    sa.UniqueConstraint("source", "source_record_id", name="uq_fact_source_record"),
)
bridge = sa.Table(
    "bridge_event_topics",
    metadata,
    sa.Column("event_id", sa.ForeignKey("fact_events.event_id"), primary_key=True),
    sa.Column("topic", sa.ForeignKey("dim_topic.topic"), primary_key=True),
)
receipts = sa.Table(
    "pipeline_receipts",
    metadata,
    sa.Column("kafka_topic", sa.String(255), primary_key=True),
    sa.Column("kafka_partition", sa.Integer, primary_key=True),
    sa.Column("kafka_offset", sa.BigInteger, primary_key=True),
    sa.Column("event_id", sa.String(64)),
    sa.Column("run_id", sa.String(128), nullable=False),
    sa.Column("status", sa.String(16), nullable=False),
    sa.Column("batch_key", sa.ForeignKey("pipeline_processing_runs.batch_key"), nullable=False),
)
errors = sa.Table(
    "pipeline_error_events",
    metadata,
    sa.Column("failure_id", sa.String(64), primary_key=True),
    sa.Column("category", sa.String(64), nullable=False),
    sa.Column("body", sa.JSON, nullable=False),
    sa.Column("batch_key", sa.ForeignKey("pipeline_processing_runs.batch_key"), nullable=False),
)
windows = sa.Table(
    "fact_event_volume_windows",
    metadata,
    sa.Column("stream_id", sa.String(64), primary_key=True),
    sa.Column("window_kind", sa.String(16), primary_key=True),
    sa.Column("dimension", sa.String(16), primary_key=True),
    sa.Column("label", sa.String(255), primary_key=True),
    sa.Column("window_start", sa.DateTime(timezone=True), primary_key=True),
    sa.Column("window_end", sa.DateTime(timezone=True), nullable=False),
    sa.Column("event_count", sa.BigInteger, nullable=False),
)
sa.Index("ix_events_published", events.c.published_at)
sa.Index("ix_events_ingested", events.c.ingested_at)
sa.Index("ix_events_source_time", events.c.source, events.c.event_time)
sa.Index("ix_events_batch", events.c.batch_key)
sa.Index("ix_bridge_topic_event", bridge.c.topic, bridge.c.event_id)
sa.Index("ix_receipts_event", receipts.c.event_id)
sa.Index("ix_receipts_run", receipts.c.run_id)
sa.Index("ix_errors_batch", errors.c.batch_key)


def create_engine(url):
    options = {
        "connect_args": {"connect_timeout": 5, "options": "-c timezone=UTC"},
        "pool_pre_ping": True,
    }
    if sa.make_url(url).get_backend_name() == "sqlite":
        options = {"connect_args": {"check_same_thread": False, "timeout": 20}}
    engine = sa.create_engine(url, hide_parameters=True, **options)
    if engine.dialect.name == "sqlite":

        @sa.event.listens_for(engine, "connect")
        def enable_fk(connection, _):
            connection.execute("PRAGMA foreign_keys=ON")

    return engine


def migrate(engine) -> None:
    config = Config()
    config.set_main_option("script_location", "migrations")
    with engine.begin() as connection:
        config.attributes["connection"] = connection
        command.upgrade(config, "head")


def insert_for(connection, table):
    backend = connection.dialect.name
    return (sqlite.insert if backend == "sqlite" else postgresql.insert)(table)


def insert_once(connection, table, rows):
    if not rows:
        return
    # Chunk statement parameters for both DB engines and PostgreSQL protocol limits.
    for index in range(0, len(rows), 250):
        connection.execute(
            insert_for(connection, table).values(rows[index : index + 250]).on_conflict_do_nothing()
        )


def run_batch(engine, callback):
    for attempt in range(3):
        try:
            with engine.begin() as conn:
                return callback(conn)
        except OperationalError:
            if attempt == 2:
                raise
            sleep(0.25 * 2**attempt)


@contextmanager
def read(engine):
    with engine.connect() as conn:
        yield conn


def store_batch(engine, stream_id, batch_id, classified):
    """Return the same durable batch output on a retry."""
    key = sha256(f"{stream_id}:{batch_id}".encode()).hexdigest()

    def transaction(conn):
        claim = (
            insert_for(conn, runs)
            .values(
                batch_key=key,
                stream_id=stream_id,
                batch_id=batch_id,
                input_count=len(classified),
                accepted_count=0,
                duplicate_count=0,
                rejected_count=0,
            )
            .on_conflict_do_nothing()
            .returning(runs.c.batch_key)
        )
        if conn.execute(claim).scalar_one_or_none():
            valid = [item["value"] for item in classified if item["valid"]]
            insert_once(conn, source, [{"source": v} for v in sorted({r["source"] for r in valid})])
            insert_once(
                conn, date, [{"day": v} for v in sorted({r["event_time"].date() for r in valid})]
            )
            labels = sorted({t for r in valid for t in r["matched_topics"]})
            insert_once(conn, topic, [{"topic": label} for label in labels])
            first = {}
            for value in valid:
                first.setdefault(value["event_id"], value)
            accepted = {}
            unique = list(first.values())
            for index in range(0, len(unique), 250):
                chunk = unique[index : index + 250]
                rows = [
                    {
                        "event_id": r["event_id"],
                        "source": r["source"],
                        "event_day": r["event_time"].date(),
                        "source_record_id": r["source_record_id"],
                        "published_at": r["published_at"],
                        "ingested_at": r["ingested_at"],
                        "processed_at": r["processed_at"],
                        "event_time": r["event_time"],
                        "internal_latency_ms": r["internal_latency_ms"],
                        "title": r["title"],
                        "is_synthetic": r["is_synthetic"],
                        "body": r["json"],
                        "batch_key": key,
                    }
                    for r in chunk
                ]
                stmt = insert_for(conn, events).values(rows).on_conflict_do_nothing()
                inserted = conn.execute(stmt.returning(events.c.event_id)).scalars().all()
                accepted.update({event_id: first[event_id] for event_id in inserted})
            insert_once(
                conn,
                bridge,
                [
                    {"event_id": eid, "topic": label}
                    for eid, r in accepted.items()
                    for label in r["matched_topics"]
                ],
            )
            rejected = [item["value"] for item in classified if not item["valid"]]
            insert_once(
                conn,
                errors,
                [
                    {
                        "failure_id": r["failure_id"],
                        "category": r["category"],
                        "body": r["json"],
                        "batch_key": key,
                    }
                    for r in rejected
                ],
            )
            new_ids = set(accepted)
            ledger = []
            for item in classified:
                r = item["value"]
                eid = r.get("event_id")
                state = "rejected"
                if item["valid"]:
                    state = "accepted" if eid in new_ids else "duplicate"
                    new_ids.discard(eid)
                ledger.append(
                    {
                        "kafka_topic": r["kafka_topic"],
                        "kafka_partition": r["kafka_partition"],
                        "kafka_offset": r["kafka_offset"],
                        "event_id": eid,
                        "run_id": r["run_id"],
                        "status": state,
                        "batch_key": key,
                    }
                )
            insert_once(conn, receipts, ledger)
            conn.execute(
                runs.update()
                .where(runs.c.batch_key == key)
                .values(
                    accepted_count=len(accepted),
                    duplicate_count=len(valid) - len(accepted),
                    rejected_count=len(rejected),
                )
            )
        counts = dict(conn.execute(sa.select(runs).where(runs.c.batch_key == key)).mappings().one())
        good = (
            conn.execute(
                sa.select(events.c.body)
                .where(events.c.batch_key == key)
                .order_by(events.c.event_id)
            )
            .scalars()
            .all()
        )
        bad = (
            conn.execute(
                sa.select(errors.c.body)
                .where(errors.c.batch_key == key)
                .order_by(errors.c.failure_id)
            )
            .scalars()
            .all()
        )
        return counts, good, bad

    return run_batch(engine, transaction)


def finish(engine, key, warehouse_ms, silver_ms, timestamp):
    run_batch(
        engine,
        lambda c: c.execute(
            runs.update()
            .where(runs.c.batch_key == key)
            .values(
                completed_at=timestamp,
                warehouse_ms=warehouse_ms,
                silver_ms=silver_ms,
            )
        ),
    )


def store_windows(engine, rows):
    def upsert(conn):
        for index in range(0, len(rows), 250):
            statement = insert_for(conn, windows).values(rows[index : index + 250])
            conn.execute(
                statement.on_conflict_do_update(
                    index_elements=list(windows.primary_key.columns),
                    set_={
                        "event_count": statement.excluded.event_count,
                        "window_end": statement.excluded.window_end,
                    },
                )
            )

    run_batch(engine, upsert)
