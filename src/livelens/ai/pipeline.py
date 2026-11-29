"""Bounded batch enrichment, Kafka acknowledgement barrier and local benchmarks."""

import json
import math
import os
import signal
from collections import Counter
from itertools import islice
from pathlib import Path
from time import monotonic, perf_counter

import pyarrow.parquet as pq

from livelens.ai.inference import Intelligence
from livelens.schema import Event, digest, utc_now
from livelens.storage import LocalSink

AI_TOPICS = ("ai.enriched", "ai.dlq", "ai.feedback", "ai.metrics", "ai.anomalies")


def events_from(path: Path, limit: int):
    paths = [path] if path.is_file() else sorted(path.rglob("*.parquet"))
    if not paths and path.is_dir():
        paths = sorted(path.rglob("*.jsonl"))
    if not paths:
        raise ValueError("No Silver Parquet or Bronze JSONL files were found")
    seen = set()
    for file in paths:
        if file.suffix == ".parquet":
            batches = pq.ParquetFile(file).iter_batches(batch_size=256)
            rows = (row for batch in batches for row in batch.to_pylist())
        else:
            with file.open(encoding="utf-8") as stream:
                yield from islice(
                    _events((json.loads(line) for line in stream if line.strip()), seen),
                    limit - len(seen),
                )
            if len(seen) >= limit:
                return
            continue
        yield from islice(_events(rows, seen), limit - len(seen))
        if len(seen) >= limit:
            return


def _events(rows, seen):
    for row in rows:
        row = row.get("event", row)
        if isinstance(row.get("source_metadata"), str):
            row["source_metadata"] = json.loads(row["source_metadata"])
        # Phase 2 Silver intentionally contains standardized text with original content hashes.
        fields = {key: row[key] for key in Event.model_fields if key in row}
        if "processing_run_id" in row:
            fields["content_hash"] = digest([fields["title"], fields.get("content")])
        event = Event.model_validate(fields)
        if event.event_id not in seen:
            seen.add(event.event_id)
            yield event


def enrich(settings, warehouse, events):
    engine = Intelligence(settings)
    count = 0
    statuses = Counter()
    events = iter(events)
    while chunk := list(islice(events, settings.batch_size)):
        rows = [prediction for event in chunk for prediction in engine.infer(event)]
        warehouse.stage(rows)
        count += len(chunk)
        statuses.update(row.status for row in rows)
        warehouse.flush()
    return {"events": count, "predictions_by_status": dict(statuses)}


def init_topics(config):
    from confluent_kafka import KafkaError, KafkaException
    from confluent_kafka.admin import NewTopic

    from livelens.streaming.kafka import admin

    client = admin(config)
    names = [config.topic(name) for name in AI_TOPICS]
    existing = client.list_topics(timeout=10).topics
    futures = (
        client.create_topics(
            [
                NewTopic(
                    name,
                    num_partitions=config.partitions,
                    replication_factor=1,
                    config={"retention.ms": str(config.retention_ms)},
                )
                for name in names
                if name not in existing
            ],
            request_timeout=10,
        )
        if any(name not in existing for name in names)
        else {}
    )
    for future in futures.values():
        try:
            future.result()
        except KafkaException as exc:
            if exc.args[0].code() != KafkaError.TOPIC_ALREADY_EXISTS:
                raise
    return names


def stream(settings, config, warehouse, group, limit=0, seconds=90):
    from confluent_kafka import KafkaException, TopicPartition

    from livelens.streaming.kafka import Publisher, diagnostic, encode

    scope = f"kafka:{config.prefix}"
    engine = Intelligence(settings)
    publisher = Publisher(config)
    consumer = diagnostic(config, group)
    active = True
    processed = 0
    totals = Counter()
    deadline = monotonic() + seconds if seconds else float("inf")
    status_key = f"stream/{config.prefix}.json"
    status = {"namespace": config.prefix, "group": group, "pid": os.getpid()}

    def report(state):
        LocalSink(settings.root).write(
            status_key,
            encode(
                {
                    **status,
                    **totals,
                    "processed": processed,
                    "state": state,
                    "at": utc_now(),
                }
            ),
        )

    def stop(*_):
        nonlocal active
        active = False

    def publish(rows, batch_id):
        publisher.send("ai.enriched", ((r["event_id"], encode(r)) for r in rows))
        failures = [r for r in rows if r["status"] in {"error", "unavailable"}]
        if failures:
            publisher.send(
                "ai.dlq",
                (
                    (
                        r["prediction_id"],
                        encode(
                            {
                                "event_id": r["event_id"],
                                "task": r["task"],
                                "model": r["model"],
                                "status": r["status"],
                                "category": r["output"].get("error_category"),
                            }
                        ),
                    )
                    for r in failures
                ),
            )
        publisher.send(
            "ai.metrics",
            [
                (
                    batch_id,
                    encode(
                        {
                            "batch": batch_id,
                            "predictions": len(rows),
                            "failed_tasks": len(failures),
                        }
                    ),
                )
            ],
        )

    previous = {sig: signal.signal(sig, stop) for sig in (signal.SIGINT, signal.SIGTERM)}
    try:
        warehouse.flush(scope, publish)
        consumer.subscribe([config.topic("validated")])
        report("running")
        while active and (not limit or processed < limit) and monotonic() < deadline:
            count = min(settings.batch_size, limit - processed) if limit else settings.batch_size
            messages = consumer.consume(count, timeout=0.8)
            if not messages:
                continue
            offsets = {}
            rows = []
            for message in messages:
                if message.error():
                    raise KafkaException(message.error())
                key = (message.topic(), message.partition())
                offsets[key] = message.offset() + 1
                try:
                    value = json.loads(message.value())
                    event = Event.model_validate(value["event"])
                    rows.extend(engine.infer(event))
                except (ValueError, KeyError, TypeError) as exc:
                    publisher.send(
                        "ai.dlq",
                        [
                            (
                                digest([*key, message.offset()]),
                                encode(
                                    {
                                        "topic": key[0],
                                        "partition": key[1],
                                        "offset": message.offset(),
                                        "category": type(exc).__name__,
                                    }
                                ),
                            )
                        ],
                    )
                    totals["invalid_messages"] += 1
            if rows:
                warehouse.stage(rows, scope, sorted((t, p, o) for (t, p), o in offsets.items()))
                totals["published_predictions"] += warehouse.flush(scope, publish)
                totals.update(r.status for r in rows)
            committed = consumer.commit(
                offsets=[TopicPartition(t, p, o) for (t, p), o in offsets.items()],
                asynchronous=False,
            )
            if any(item.error for item in committed):
                raise RuntimeError("Kafka rejected one or more offset commits; resume to retry")
            processed += len(messages)
            report("running")
    except BaseException:
        report("interrupted")
        raise
    else:
        report("stopped")
    finally:
        consumer.close()
        for sig, handler in previous.items():
            signal.signal(sig, handler)
    return {"processed": processed, **totals}


def benchmark(config, warehouse, sizes, output):
    import psutil

    from livelens.connectors import simulate
    from livelens.schema import normalize

    process = psutil.Process()
    start = perf_counter()
    engine = Intelligence(config)
    loading = perf_counter() - start
    rows = []
    for size in sizes:
        samples = []
        batch = []
        stored = 0
        failed = 0
        writing = 0.0
        start = perf_counter()
        for raw in simulate(size, 27 + size, "normal", ["technology", "cloud"]):
            event = normalize("simulator", raw, {})
            before = perf_counter()
            values = engine.infer(event)
            failed += sum(item.status in {"error", "unavailable"} for item in values)
            samples.append((perf_counter() - before) * 1000)
            batch.extend(values)
            if len(samples) % config.batch_size == 0 or len(samples) == size:
                before = perf_counter()
                warehouse.stage(batch)
                stored += warehouse.flush()
                writing += perf_counter() - before
                batch.clear()
        elapsed = perf_counter() - start
        sorted_samples = sorted(samples)
        rows.append(
            {
                "events": size,
                "profile": config.profile,
                "seconds": elapsed,
                "events_per_second": size / elapsed,
                "model_setup_seconds": loading,
                "first_event_ms": samples[0],
                "persistence_seconds": writing,
                "stored_predictions": stored,
                "failed_tasks": failed,
                "rss_bytes_at_end": process.memory_info().rss,
                **{f"p{p}_ms": sorted_samples[math.ceil(size * p / 100) - 1] for p in (50, 95, 99)},
            }
        )
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")
    return rows
