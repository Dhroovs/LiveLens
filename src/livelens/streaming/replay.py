"""Controlled historical and corrected-event streams."""

import json
import sqlite3
import time
from collections.abc import Iterator
from pathlib import Path

import pyarrow.parquet as pq

from livelens.schema import Event
from livelens.streaming.kafka import Publisher, diagnostic, encode, envelope, messages


def archived_events(path: Path) -> Iterator[dict]:
    files = [path] if path.is_file() else sorted(path.rglob("*.jsonl"))
    if not files and path.is_dir():
        files = sorted(path.rglob("*.parquet"))
    if not files:
        raise ValueError("No Bronze JSONL or Parquet files were found")
    for file in files:
        if file.suffix == ".jsonl":
            with file.open(encoding="utf-8") as handle:
                for line in handle:
                    if line.strip():
                        yield json.loads(line)
        elif file.suffix == ".parquet":
            for page in pq.ParquetFile(file).iter_batches(batch_size=500):
                for row in page.to_pylist():
                    if isinstance(row["source_metadata"], str):
                        row["source_metadata"] = json.loads(row["source_metadata"])
                    yield row
        else:
            raise ValueError("Replay accepts Bronze JSONL or Parquet")


def retained(config, name, group, seconds, scan_limit):
    consumer = diagnostic(config, group)
    try:
        for message in messages(consumer, config.topic(name), scan_limit, seconds):
            try:
                record = json.loads(message.value())
            except (ValueError, TypeError):
                continue
            if isinstance(record, dict):
                value = record.get("event", record)
                if isinstance(value, dict):
                    yield value
    finally:
        consumer.close()


def replay(config, args):
    from datetime import date

    if args.limit < 1 or not 0 <= args.rate <= 10000:
        raise ValueError("Replay limit must be positive and rate must be within 0–10,000")
    if args.destination == "raw" and not args.allow_live:
        raise ValueError("Publishing replay into the live topic requires --allow-live")
    lower = date.fromisoformat(args.from_date) if args.from_date else None
    upper = date.fromisoformat(args.to_date) if args.to_date else None
    if lower and upper and lower > upper:
        raise ValueError("Replay start date must precede the end date")
    if args.path and args.kafka_from:
        raise ValueError("Select either a Bronze path or a retained Kafka topic")
    publisher = Publisher(config)
    records = (
        retained(config, args.kafka_from, f"replay-{args.run_id}", 15, min(args.limit * 20, 100000))
        if args.kafka_from
        else archived_events(args.path or Path("data/bronze"))
    )
    sent = 0
    buffer = []
    started = time.monotonic()
    try:
        for item in records:
            event = Event.model_validate(item)
            day = event.ingested_at.date()
            if (
                (lower and day < lower)
                or (upper and day > upper)
                or (args.source and event.source != args.source)
                or (args.topic_filter and args.topic_filter not in event.matched_topics)
            ):
                continue
            buffer.append((event.event_id, encode(envelope(event, args.run_id))))
            if args.rate:
                time.sleep(max(0, started + (sent + len(buffer)) / args.rate - time.monotonic()))
            if len(buffer) >= config.batch_messages or sent + len(buffer) == args.limit:
                sent += publisher.send(args.destination, buffer)
                buffer.clear()
            if sent >= args.limit:
                break
        if buffer:
            sent += publisher.send(args.destination, buffer)
    finally:
        records.close()
    return {"run_id": args.run_id, "delivered": sent, "topic": config.topic(args.destination)}


def corrected(config, failure, path, run_id):
    from livelens.streaming.kafka import MAX_DLQ_ATTEMPTS

    attempt = int(failure["retry_attempt"]) + 1
    if attempt > MAX_DLQ_ATTEMPTS:
        raise ValueError("This DLQ record has reached its replay limit")
    event = Event.model_validate_json(path.read_bytes())
    if failure["event_id"] and event.event_id != failure["event_id"]:
        raise ValueError("The corrected event must preserve the original event identity")
    config.root.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(config.root / "dlq-replay.sqlite", timeout=30)
    try:
        with conn:
            conn.execute("BEGIN IMMEDIATE")
            conn.execute("CREATE TABLE IF NOT EXISTS replay (id TEXT PRIMARY KEY)")
            if conn.execute("SELECT 1 FROM replay WHERE id=?", (failure["failure_id"],)).fetchone():
                raise ValueError("This failure has already been acknowledged for replay")
            value = encode(envelope(event, run_id, attempt))
            sent = Publisher(config).send("replay", [(event.event_id, value)])
            conn.execute("INSERT INTO replay VALUES (?)", (failure["failure_id"],))
    finally:
        conn.close()
    return {"run_id": run_id, "attempt": attempt, "delivered": sent}
