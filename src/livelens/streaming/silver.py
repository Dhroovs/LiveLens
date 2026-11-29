"""Deterministic, typed Parquet files and bounded cross-sink reconciliation."""

import io
import json
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq
import sqlalchemy as sa

from livelens.storage import LocalSink, ObjectSink
from livelens.streaming import database

STRINGS = (
    "event_id",
    "schema_version",
    "source",
    "source_record_id",
    "event_type",
    "title",
    "content",
    "canonical_url",
    "source_metadata",
    "content_hash",
    "run_id",
    "correlation_id",
    "kafka_topic",
    "processing_run_id",
    "event_time_basis",
)
TIMES = ("published_at", "ingested_at", "event_time", "processed_at", "produced_at")
SCHEMA = pa.schema(
    [(name, pa.string()) for name in STRINGS]
    + [(name, pa.timestamp("us", tz="UTC")) for name in TIMES]
    + [
        ("matched_topics", pa.list_(pa.string())),
        ("is_synthetic", pa.bool_()),
        ("kafka_partition", pa.int32()),
        ("kafka_offset", pa.int64()),
        ("internal_latency_ms", pa.float64()),
        ("replay_attempt", pa.int32()),
    ]
)


class Silver:
    def __init__(self, config):
        self.root = config.root
        self.prefix = f"silver/stream={config.prefix}"
        if config.silver_bucket:
            self.sink = ObjectSink(config.timeout_ms / 1000)
            self.sink.bucket = config.silver_bucket
        else:
            self.sink = LocalSink(self.root)

    def write(self, key, rows):
        groups = defaultdict(list)
        for row in rows:
            day = row["event_time"][:10]
            prefix = f"{self.prefix}/date={day}/source={row['source']}"
            mapped = {
                **row,
                "source_metadata": json.dumps(row["source_metadata"], sort_keys=True),
                **{
                    name: datetime.fromisoformat(row[name]) if row.get(name) else None
                    for name in TIMES
                },
            }
            groups[prefix].append(mapped)
        size = 0
        for prefix, group in groups.items():
            output = io.BytesIO()
            pq.write_table(pa.Table.from_pylist(group, schema=SCHEMA), output, compression="zstd")
            data = output.getvalue()
            self.sink.write(f"{prefix}/batch-{key}.parquet", data)
            size += len(data)
        return size

    def files(self):
        if isinstance(self.sink, LocalSink):
            for path in sorted((self.root / self.prefix).rglob("*.parquet")):
                yield path.name, path
            return
        client = self.sink.client
        for page in client.get_paginator("list_objects_v2").paginate(
            Bucket=self.sink.bucket, Prefix=self.prefix + "/"
        ):
            for item in page.get("Contents", []):
                key = item["Key"]
                if key.endswith(".parquet"):
                    with client.get_object(Bucket=self.sink.bucket, Key=key)["Body"] as body:
                        yield Path(key).name, io.BytesIO(body.read())


def reconcile(engine, silver: Silver, run_id: str, expected: int | None = None) -> dict:
    ledger = database.receipts
    with database.read(engine) as conn:
        rows = conn.execute(sa.select(ledger).where(ledger.c.run_id == run_id)).mappings().all()
        statuses = Counter(row["status"] for row in rows)
        wanted = {row["event_id"] for row in rows if row["status"] == "accepted"}
        keys = {row["batch_key"] for row in rows}
        stored = set()
        pending = 0
        batches = list(keys)
        for index in range(0, len(batches), 250):
            group = batches[index : index + 250]
            stored.update(
                conn.execute(
                    sa.select(database.events.c.event_id).where(
                        database.events.c.batch_key.in_(group)
                    )
                ).scalars()
            )
            pending += len(
                conn.execute(
                    sa.select(database.runs.c.batch_key).where(
                        database.runs.c.batch_key.in_(group), database.runs.c.completed_at.is_(None)
                    )
                ).all()
            )
    seen = Counter()
    silver_bytes = 0
    for name, file in silver.files():
        if name.removeprefix("batch-").removesuffix(".parquet") in keys:
            silver_bytes += (
                file.stat().st_size if isinstance(file, Path) else file.getbuffer().nbytes
            )
            seen.update(pq.ParquetFile(file).read(columns=["event_id"])["event_id"].to_pylist())
    missing = sorted(wanted - seen.keys() | wanted - stored)
    unexpected = sorted(seen.keys() - stored)
    duplicate = sorted(event_id for event_id in stored if seen[event_id] > 1)
    unaccounted = max(0, expected - len(rows)) if expected is not None else None
    unexpected_receipts = max(0, len(rows) - expected) if expected is not None else None
    return {
        "run_id": run_id,
        "receipts": len(rows),
        "outcomes": dict(statuses),
        "warehouse_events": len(wanted & stored),
        "silver_events": len(wanted & seen.keys()),
        "silver_bytes_for_touched_batches": silver_bytes,
        "unexpected_silver_ids": unexpected,
        "missing_ids": missing,
        "duplicate_silver_ids": duplicate,
        "pending_batches": pending,
        "expected_arrivals": expected,
        "unaccounted_arrivals": unaccounted,
        "unexpected_receipts": unexpected_receipts,
        "ok": (bool(rows) or expected == 0)
        and not (
            missing or unexpected or duplicate or pending or unaccounted or unexpected_receipts
        ),
    }
