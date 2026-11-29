"""Prediction warehouse, exact vector retrieval and durable enrichment publication."""

import json
from pathlib import Path

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq
import sqlalchemy as sa

from livelens.ai.inference import Prediction
from livelens.schema import digest, utc_now
from livelens.storage import LocalSink
from livelens.streaming.database import create_engine, insert_for

metadata = sa.MetaData()
batches = sa.Table(
    "ai_batches",
    metadata,
    sa.Column("id", sa.String(64), primary_key=True),
    sa.Column("delivery_scope", sa.String(100), nullable=False),
    sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    sa.Column("published_at", sa.DateTime(timezone=True)),
)
models = sa.Table(
    "ai_model_versions",
    metadata,
    sa.Column("id", sa.String(64), primary_key=True),
    sa.Column("task", sa.String(32), nullable=False),
    sa.Column("name", sa.String(160), nullable=False),
    sa.Column("version", sa.String(100), nullable=False),
)
predictions = sa.Table(
    "ai_predictions",
    metadata,
    sa.Column("id", sa.String(64), primary_key=True),
    sa.Column("event_id", sa.String(64), nullable=False, index=True),
    sa.Column("model_id", sa.ForeignKey("ai_model_versions.id"), nullable=False),
    sa.Column("batch_id", sa.ForeignKey("ai_batches.id"), nullable=False, index=True),
    sa.Column("task", sa.String(32), nullable=False, index=True),
    sa.Column("label", sa.String(120)),
    sa.Column("status", sa.String(24), nullable=False),
    sa.Column("confidence", sa.Float),
    sa.Column("language", sa.String(16), nullable=False),
    sa.Column("source", sa.String(32), nullable=False),
    sa.Column("event_time", sa.DateTime(timezone=True)),
    sa.Column("inferred_at", sa.DateTime(timezone=True)),
    sa.Column("duration_ms", sa.Float),
    sa.Column("body", sa.JSON, nullable=False),
)
feedback = sa.Table(
    "ai_feedback",
    metadata,
    sa.Column("id", sa.String(64), primary_key=True),
    sa.Column("prediction_id", sa.ForeignKey("ai_predictions.id"), nullable=False, index=True),
    sa.Column("correction", sa.String(120), nullable=False),
    sa.Column("note", sa.String(500), nullable=False),
    sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
)

analysis_runs = sa.Table(
    "ai_analysis_runs",
    metadata,
    sa.Column("id", sa.String(64), primary_key=True),
    sa.Column("kind", sa.String(24), nullable=False),
    sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    sa.Column("result", sa.JSON, nullable=False),
)
sa.Index("ix_ai_analysis_kind", analysis_runs.c.kind, analysis_runs.c.created_at)

PARQUET = pa.schema(
    [
        ("prediction_id", pa.string()),
        ("event_id", pa.string()),
        ("task", pa.string()),
        ("model", pa.string()),
        ("version", pa.string()),
        ("status", pa.string()),
        ("label", pa.string()),
        ("source", pa.string()),
        ("inferred_at", pa.timestamp("us", tz="UTC")),
        ("event_time", pa.timestamp("us", tz="UTC")),
        ("confidence", pa.float64()),
        ("calibrated_confidence", pa.float64()),
        ("output_json", pa.string()),
        ("language", pa.string()),
        ("duration_ms", pa.float64()),
        ("is_synthetic", pa.bool_()),
    ]
)


class Warehouse:
    def __init__(self, root: Path, url=None):
        root.mkdir(parents=True, exist_ok=True)
        self.root = root
        self.engine = create_engine(
            url or sa.URL.create("sqlite", database=str(root / "ai.sqlite"))
        )
        self.postgres = self.engine.dialect.name == "postgresql"

    def migrate(self, vector=False):
        if vector and not self.postgres:
            raise ValueError("pgvector requires PostgreSQL")
        with self.engine.begin() as conn:
            if not self.postgres:
                metadata.create_all(conn)
            else:
                from alembic import command
                from alembic.config import Config

                config = Config()
                config.set_main_option("script_location", "migrations/ai")
                config.attributes["connection"] = conn
                command.upgrade(config, "head")
            if vector:
                conn.execute(sa.text("CREATE EXTENSION IF NOT EXISTS vector"))
                conn.execute(
                    sa.text("""CREATE TABLE IF NOT EXISTS ai_vectors (
                    prediction_id varchar(64) PRIMARY KEY REFERENCES ai_predictions(id),
                    revision varchar(100) NOT NULL, embedding vector(384) NOT NULL)""")
                )
                conn.execute(
                    sa.text(
                        "CREATE INDEX IF NOT EXISTS ix_ai_vector_revision ON ai_vectors (revision)"
                    )
                )

    def has_vectors(self, conn):
        return self.postgres and sa.inspect(conn).has_table("ai_vectors")

    def stage(self, values: list[Prediction], scope="archive", evidence=None) -> str:
        identifier = digest([scope, sorted(row.prediction_id for row in values), evidence])
        with self.engine.begin() as conn:
            claimed = conn.execute(
                insert_for(conn, batches)
                .values(
                    id=identifier,
                    delivery_scope=scope,
                    created_at=utc_now(),
                )
                .on_conflict_do_nothing()
                .returning(batches.c.id)
            ).scalar_one_or_none()
            if claimed is None:
                return identifier
            have_vectors = self.has_vectors(conn)
            for row in values:
                model_id = digest([row.task, row.model, row.version])
                conn.execute(
                    insert_for(conn, models)
                    .values(
                        id=model_id,
                        task=row.task,
                        name=row.model,
                        version=row.version,
                    )
                    .on_conflict_do_nothing()
                )
                new = conn.execute(
                    insert_for(conn, predictions)
                    .values(
                        id=row.prediction_id,
                        event_id=row.event_id,
                        model_id=model_id,
                        batch_id=identifier,
                        task=row.task,
                        label=row.label,
                        status=row.status,
                        confidence=row.calibrated_confidence
                        if row.calibrated_confidence is not None
                        else row.confidence,
                        source=row.source,
                        language=row.language,
                        event_time=row.event_time,
                        inferred_at=row.inferred_at,
                        duration_ms=row.duration_ms,
                        body=row.model_dump(mode="json"),
                    )
                    .on_conflict_do_nothing()
                    .returning(predictions.c.id)
                ).scalar_one_or_none()
                if have_vectors and new and row.task == "embedding" and row.output.get("vector"):
                    conn.execute(
                        sa.text("""INSERT INTO ai_vectors(prediction_id, revision, embedding)
                        VALUES (:id, :revision, CAST(:vector AS vector)) ON CONFLICT DO NOTHING"""),
                        {
                            "id": row.prediction_id,
                            "revision": row.revision,
                            "vector": json.dumps(row.output["vector"]),
                        },
                    )
        return identifier

    def flush(self, scope="archive", publish=None) -> int:
        delivered = 0
        while True:
            # Row locks serialize workers sharing a Kafka namespace.
            with self.engine.begin() as conn:
                query = (
                    sa.select(batches)
                    .where(batches.c.delivery_scope == scope, batches.c.published_at.is_(None))
                    .order_by(batches.c.created_at, batches.c.id)
                    .limit(1)
                )
                if self.postgres:
                    query = query.with_for_update()
                batch = conn.execute(query).mappings().one_or_none()
                if batch is None:
                    return delivered
                rows = (
                    conn.execute(
                        sa.select(predictions.c.body)
                        .where(predictions.c.batch_id == batch["id"])
                        .order_by(predictions.c.id)
                    )
                    .scalars()
                    .all()
                )
                if rows:
                    self.write_parquet(batch, rows)
                    if publish:
                        publish(rows, batch["id"])
                    delivered += len(rows)
                conn.execute(
                    batches.update()
                    .where(batches.c.id == batch["id"])
                    .values(published_at=utc_now())
                )

    def write_parquet(self, batch, rows):
        import io
        from datetime import datetime

        records = [
            {
                **row,
                "inferred_at": datetime.fromisoformat(row["inferred_at"]),
                "event_time": datetime.fromisoformat(row["event_time"]),
                "output_json": json.dumps(row["output"], ensure_ascii=False),
            }
            for row in rows
        ]
        buffer = io.BytesIO()
        pq.write_table(pa.Table.from_pylist(records, schema=PARQUET), buffer, compression="zstd")
        day = batch["created_at"].date().isoformat()
        LocalSink(self.root).write(
            f"enriched/schema=1.0/date={day}/batch-{batch['id']}.parquet", buffer.getvalue()
        )

    def list(self, task=None, limit=1000):
        query = (
            sa.select(predictions.c.body).order_by(predictions.c.inferred_at.desc()).limit(limit)
        )
        if task:
            query = query.where(predictions.c.task == task)
        with self.engine.connect() as conn:
            return conn.execute(query).scalars().all()

    def search(self, vector, revision, limit=5, source=None, topic=None, since=None, until=None):
        if not 1 <= limit <= 100 or len(vector) != 384 or not np.isfinite(vector).all():
            raise ValueError(
                "Search requires a finite 384-dimensional vector and limit from 1 to 100"
            )
        params = {
            "vec": json.dumps(vector),
            "revision": revision,
            "source": source,
            "topic": topic,
            "since": since,
            "until": until,
            "limit": limit,
        }
        with self.engine.connect() as conn:
            if self.has_vectors(conn):
                sql = sa.text("""SELECT p.event_id, p.source, p.event_time,
                    1-(v.embedding <=> CAST(:vec AS vector)) AS similarity
                    FROM ai_vectors v JOIN ai_predictions p ON p.id=v.prediction_id
                    WHERE v.revision=:revision
                    AND (CAST(:source AS text) IS NULL OR p.source=:source)
                    AND (CAST(:since AS timestamptz) IS NULL OR p.event_time>=:since)
                    AND (CAST(:until AS timestamptz) IS NULL OR p.event_time<=:until)
                    AND (CAST(:topic AS text) IS NULL OR EXISTS (
                    SELECT 1 FROM json_array_elements_text(p.body->'topics') AS item(t)
                    WHERE item.t=:topic))
                    ORDER BY v.embedding <=> CAST(:vec AS vector), p.event_id LIMIT :limit""")
                return [dict(row) for row in conn.execute(sql, params).mappings()]
        ranked = []
        for row in self.list("embedding", 10000):
            if (
                row["revision"] != revision
                or not row["output"].get("vector")
                or source
                and row["source"] != source
                or topic
                and topic not in row["topics"]
                or since
                and row["event_time"] < since
                or until
                and row["event_time"] > until
            ):
                continue
            ranked.append(
                {
                    "event_id": row["event_id"],
                    "source": row["source"],
                    "event_time": row["event_time"],
                    "similarity": float(np.clip(np.dot(row["output"]["vector"], vector), -1, 1)),
                }
            )
        return sorted(ranked, key=lambda row: (-row["similarity"], row["event_id"]))[:limit]

    def record_analysis(self, kind: str, result: dict) -> str:
        identity = digest([kind, result])
        with self.engine.begin() as conn:
            conn.execute(
                insert_for(conn, analysis_runs)
                .values(
                    id=identity,
                    kind=kind,
                    created_at=utc_now(),
                    result=result,
                )
                .on_conflict_do_nothing()
            )
        return identity

    def feedback(self, prediction_id, correction, note=""):
        timestamp = utc_now()
        with self.engine.begin() as conn:
            original = conn.execute(
                sa.select(predictions.c.task).where(predictions.c.id == prediction_id)
            ).scalar_one_or_none()
            if original is None:
                raise ValueError("Prediction was not found")
            if original == "sentiment" and correction not in {"negative", "neutral", "positive"}:
                raise ValueError("Sentiment corrections must use the canonical label space")
            identity = digest([prediction_id, correction, note, timestamp.isoformat()])
            conn.execute(
                feedback.insert().values(
                    id=identity,
                    prediction_id=prediction_id,
                    correction=correction,
                    note=note,
                    created_at=timestamp,
                )
            )
        return identity
