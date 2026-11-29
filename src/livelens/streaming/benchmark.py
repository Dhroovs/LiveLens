"""Measure acknowledged Kafka publication and downstream completion for isolated runs."""

import json
import math
import time
from pathlib import Path
from statistics import mean
from uuid import uuid4

import sqlalchemy as sa

from livelens.config import load_config
from livelens.connectors import simulate
from livelens.schema import normalize
from livelens.streaming import database
from livelens.streaming.kafka import Publisher, encode, envelope
from livelens.streaming.silver import Silver, reconcile


def publish_load(config, args, count, rate, run_id, seed):
    _, _, topics = load_config()
    publisher = Publisher(config)
    start = time.monotonic()
    records = simulate(count, seed, "normal", topics)
    sent = 0
    batch = []
    for index, record in enumerate(records):
        event = normalize("simulator", record, topics)
        batch.append((event.event_id, encode(envelope(event, run_id))))
        if rate:
            # Acknowledge smaller batches during paced runs to avoid artificial queue latency.
            time.sleep(max(0, start + (index + 1) / rate - time.monotonic()))
        effective_batch = (
            min(config.batch_messages, max(1, int(rate))) if rate else config.batch_messages
        )
        if len(batch) >= effective_batch:
            sent += publisher.send("raw", batch)
            batch.clear()
    sent += publisher.send("raw", batch)
    return sent, time.monotonic() - start


def completion(engine, run_id, expected, seconds):
    ledger = database.receipts
    runs = database.runs
    deadline = time.monotonic() + seconds
    details = []
    while time.monotonic() < deadline:
        with database.read(engine) as conn:
            stored = conn.execute(
                sa.select(sa.func.count())
                .select_from(ledger.join(runs))
                .where(ledger.c.run_id == run_id, runs.c.completed_at.is_not(None))
            ).scalar_one()
            if stored >= expected:
                details = conn.execute(
                    sa.select(
                        database.events.c.internal_latency_ms, database.events.c.batch_key
                    ).join(
                        ledger,
                        sa.and_(
                            ledger.c.event_id == database.events.c.event_id,
                            ledger.c.status == "accepted",
                            ledger.c.run_id == run_id,
                        ),
                    )
                ).all()
                batch_keys = {row.batch_key for row in details}
                measurements = conn.execute(
                    sa.select(runs.c.warehouse_ms, runs.c.silver_ms).where(
                        runs.c.batch_key.in_(batch_keys)
                    )
                ).all()
                return details, measurements
        time.sleep(0.5)
    raise RuntimeError(f"Benchmark run {run_id} did not complete before timeout")


def run(config, engine, args):
    if (
        any(not 0 < size <= 100000 for size in args.sizes)
        or any(not 0 <= rate <= 10000 for rate in args.rates)
        or not 0 < args.wait <= 14400
    ):
        raise ValueError("Invalid benchmark workload, send rate or wait limit")
    rows = []
    for count in args.sizes:
        for rate in args.rates:
            token = uuid4()
            started = time.monotonic()
            sent, delivered_seconds = publish_load(
                config, args, count, rate, token.hex, token.int % 2**63
            )
            details, measurements = completion(engine, token.hex, sent, args.wait)
            total = time.monotonic() - started
            samples = sorted(row.internal_latency_ms for row in details)
            percentiles = (
                {f"p{p}_ms": samples[math.ceil(len(samples) * p / 100) - 1] for p in (50, 95, 99)}
                if samples
                else {}
            )
            integrity = reconcile(engine, Silver(config), token.hex, sent)
            rows.append(
                {
                    "run_id": token.hex,
                    "sent": sent,
                    "configured_rate": rate,
                    "producer_seconds": delivered_seconds,
                    "end_to_end_seconds": total,
                    "producer_events_per_second": sent / delivered_seconds,
                    "completed_events_per_second": sent / total,
                    "mean_processing_latency_ms": mean(samples) if samples else None,
                    "mean_warehouse_ms": mean(row.warehouse_ms for row in measurements)
                    if measurements
                    else None,
                    "mean_silver_ms": mean(row.silver_ms for row in measurements)
                    if measurements
                    else None,
                    **percentiles,
                    "reconciliation": integrity,
                }
            )
    report = {
        "prefix": config.prefix,
        "partitions": config.partitions,
        "trigger": config.trigger,
        "max_offsets": config.max_offsets,
        "results": rows,
    }
    output = (
        Path("reports/phase2/streaming-benchmark.json")
        if args.output == Path("reports/phase1/benchmark.json")
        else args.output
    )
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report
