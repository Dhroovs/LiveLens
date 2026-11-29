"""Kafka Structured Streaming, native projections and durable micro-batches."""

import json
import logging
import math
import os
import signal
from datetime import UTC, datetime, timedelta
from itertools import islice
from pathlib import Path
from statistics import mean
from time import perf_counter
from uuid import uuid4

from pydantic import ValidationError
from pyspark.sql import SparkSession
from pyspark.sql import functions as F

from livelens.schema import Event, digest, utc_now
from livelens.storage import LocalSink, jsonl
from livelens.streaming import database
from livelens.streaming.kafka import Envelope, Publisher, encode
from livelens.streaming.silver import Silver

log = logging.getLogger("livelens")
VERSION = "4.3.0"
ENVELOPE_SCHEMA = """
STRUCT<envelope_version:STRING, correlation_id:STRING, run_id:STRING, produced_at:STRING,
replay_attempt:INT, upstream_rejection:STRUCT<error_category:STRING>,
event:STRUCT<event_id:STRING, schema_version:STRING, source:STRING, source_record_id:STRING,
event_type:STRING, title:STRING, content:STRING, canonical_url:STRING, published_at:STRING,
ingested_at:STRING, matched_topics:ARRAY<STRING>, is_synthetic:BOOLEAN, content_hash:STRING>>
"""
FILE_SCHEMA = "value STRING, topic STRING, partition INT, offset LONG, timestamp TIMESTAMP"
WINDOWS = {
    "minute": ("1 minute", "1 minute"),
    "five": ("5 minutes", "5 minutes"),
    "sliding": ("5 minutes", "1 minute"),
}


def session(config, kafka=True):
    builder = (
        SparkSession.builder.master(config.master)
        .appName("LiveLens")
        .config("spark.sql.session.timeZone", "UTC")
        .config("spark.sql.shuffle.partitions", config.shuffle_partitions)
        .config(
            "spark.driver.bindAddress",
            "0.0.0.0" if os.getenv("LIVELENS_CONTAINER") else "127.0.0.1",
        )
        .config("spark.sql.adaptive.enabled", "false")
        .config("spark.ui.enabled", "true")
        .config("spark.sql.streaming.numRecentProgressUpdates", "8")
    )
    jars = os.getenv("LIVELENS_SPARK_JARS")
    if jars:
        builder = builder.config("spark.jars", jars)
    elif kafka:
        builder = builder.config("spark.jars.ivy", str((config.root / "ivy").resolve())).config(
            "spark.jars.packages",
            f"org.apache.spark:spark-sql-kafka-0-10_2.13:{VERSION},"
            f"org.postgresql:postgresql:{config.jdbc_version}",
        )
    spark = builder.getOrCreate()
    spark.sparkContext.setLogLevel(os.getenv("LIVELENS_SPARK_LOG_LEVEL", "WARN"))
    return spark


def kafka_source(spark, config, names):
    return (
        spark.readStream.format("kafka")
        .option("kafka.bootstrap.servers", config.bootstrap)
        .option("subscribe", ",".join(config.topic(name) for name in names))
        .option("startingOffsets", "earliest")
        .option("failOnDataLoss", "true")
        .option("maxOffsetsPerTrigger", config.max_offsets)
        .load()
        .selectExpr("CAST(value AS STRING) AS value", "topic", "partition", "offset", "timestamp")
    )


def project(frame):
    parsed = frame.withColumn("envelope", F.from_json("value", ENVELOPE_SCHEMA))
    event = F.col("envelope.event")
    return parsed.select(
        "value",
        "topic",
        "partition",
        "offset",
        "envelope",
        F.unix_micros("timestamp").alias("arrival_us"),
        F.lower(F.trim(event.source)).alias("normalized_source"),
        F.trim(F.regexp_replace(event.title, r"\s+", " ")).alias("clean_title"),
        F.trim(F.regexp_replace(event.content, r"\s+", " ")).alias("clean_content"),
        F.array_sort(
            F.array_distinct(
                F.filter(
                    F.transform(event.matched_topics, lambda label: F.trim(label)),
                    lambda label: label != "",
                )
            )
        ).alias("clean_topics"),
        F.try_to_timestamp(event.published_at).alias("parsed_publication"),
        F.try_to_timestamp(event.ingested_at).alias("parsed_ingestion"),
    )


def classify(row, stream_id: str, now: datetime):
    """Enforce the canonical event contract at the bounded foreachBatch boundary."""
    coordinates = {
        "kafka_topic": row.topic,
        "kafka_partition": row.partition,
        "kafka_offset": row.offset,
    }
    evt_id = None
    run_id = "unattributed"
    attempt = 0
    original = None
    category = "invalid_contract"
    reason = "The message does not satisfy the Phase 1 event contract"
    try:
        arrival = datetime.fromtimestamp(row.arrival_us / 1_000_000, UTC)
        original = json.loads(row.value)
        if not isinstance(original, dict):
            raise TypeError("Expected a JSON object")
        event_body = original.get("event", original)
        if isinstance(event_body, dict):
            value = event_body.get("event_id")
            if isinstance(value, str) and len(value) == 64:
                evt_id = value
        raw_run = original.get("run_id")
        if isinstance(raw_run, str) and 0 < len(raw_run) <= 128 and "event" in original:
            run_id = raw_run
        if "event" in original:
            attempt_value = original.get("replay_attempt")
            if isinstance(attempt_value, int) and attempt_value in (0, 1, 2):
                attempt = attempt_value
            if original.get("upstream_rejection"):
                category = "upstream_quarantine"
                reason = "Phase 1 quarantined this record before publishing"
                raise ValueError(reason)
            wrapped = Envelope.model_validate(original)
            event, produced, correlation = (
                wrapped.event,
                wrapped.produced_at,
                wrapped.correlation_id,
            )
        else:
            event = Event.model_validate(original)
            produced = arrival
            correlation = event.event_id
        if max(event.published_at or event.ingested_at, event.ingested_at) > arrival + timedelta(
            minutes=5
        ):
            category = "future_timestamp"
            reason = "Publication or ingestion exceeds the broker time by over five minutes"
            raise ValueError(reason)
        event_time = event.published_at or event.ingested_at
        topics = (
            row.clean_topics
            if "event" in original
            else sorted({label.strip() for label in event.matched_topics if label.strip()})
        )
        title = row.clean_title if "event" in original else " ".join(event.title.split())
        content = (
            row.clean_content
            if "event" in original
            else " ".join(event.content.split())
            if event.content
            else None
        )
        if not title or any(len(label) > 255 for label in topics):
            raise ValueError("Unusable title or topic")
        output = {
            **event.model_dump(mode="json"),
            **coordinates,
            "title": title,
            "content": content,
            "matched_topics": topics,
            "run_id": run_id,
            "correlation_id": correlation,
            "processing_run_id": stream_id,
            "replay_attempt": attempt,
            "produced_at": produced.isoformat(),
            "processed_at": now.isoformat(),
            "event_time": event_time.isoformat(),
            "event_time_basis": "publication" if event.published_at else "ingestion",
            "internal_latency_ms": (now - arrival).total_seconds() * 1000,
        }
        # Keep the Bronze content hash and immutable source event separately from cleaned text.
        output["event"] = event.model_dump(mode="json")
        return {
            "valid": True,
            "value": {
                **output,
                "published_at": event.published_at,
                "ingested_at": event.ingested_at,
                "processed_at": now,
                "event_time": event_time,
                "json": output,
            },
        }
    except (json.JSONDecodeError, UnicodeError, TypeError, OverflowError):
        category, reason = "malformed_json", "Kafka value cannot be decoded as a JSON object"
    except (ValidationError, ValueError):
        pass
    safe = None
    if isinstance(original, dict):
        fixture = original.get("event", original)
        if isinstance(fixture, dict) and fixture.get("source") == "simulator":
            allowed = set(Event.model_fields)
            safe = {key: value for key, value in fixture.items() if key in allowed}
            if len(encode(safe)) > 4096:
                safe = None
    failure = {
        **coordinates,
        "event_id": evt_id,
        "run_id": run_id,
        "category": category,
        "reason": reason,
        "stage": "stream_validation",
        "rejected_at": now.isoformat(),
        "failure_id": digest(list(coordinates.values())),
        "retry_attempt": attempt,
        "original_payload": safe,
    }
    return {"valid": False, "value": {**failure, "json": failure}}


def stream_identity(config, name):
    marker = config.checkpoint(name).parent / f"{name}.identity"
    marker.parent.mkdir(parents=True, exist_ok=True)
    try:
        with marker.open("x", encoding="ascii") as handle:
            handle.write(uuid4().hex)
    except FileExistsError:
        pass
    return marker.read_text(encoding="ascii").strip()


def snapshot(config, name, data):
    LocalSink(config.root).write(f"metrics/{config.prefix}/{name}.json", encode(data) + b"\n")


def core_callback(config, engine, publisher, stream_id):
    silver = Silver(config)
    silver.sink.health()

    def process(frame, batch_id):
        started = perf_counter()
        now = utc_now()
        limit = config.max_offsets * 2 + 64
        iterator = frame.orderBy("topic", "partition", "offset").toLocalIterator()
        try:
            classified = [classify(row, stream_id, now) for row in islice(iterator, limit + 1)]
        finally:
            iterator.close()
        if not classified:
            return
        if len(classified) > limit:
            raise RuntimeError("Micro-batch exceeds the bounded driver limit")
        warehouse_start = perf_counter()
        counts, valid, failed = database.store_batch(engine, stream_id, batch_id, classified)
        if counts["completed_at"]:
            return
        warehouse_ms = (perf_counter() - warehouse_start) * 1000
        written = perf_counter()
        byte_count = silver.write(counts["batch_key"], valid)
        silver_ms = (perf_counter() - written) * 1000
        if failed:
            LocalSink(config.root).write(
                f"quarantine/{config.prefix}/batch-{counts['batch_key']}.jsonl", jsonl(failed)
            )
        latencies = sorted(row["internal_latency_ms"] for row in valid)
        percentiles = (
            {
                f"p{p}_latency_ms": latencies[math.ceil(len(latencies) * p / 100) - 1]
                for p in (50, 95, 99)
            }
            if latencies
            else {}
        )
        metrics = {
            **counts,
            **percentiles,
            "latency_samples": len(latencies),
            "mean_latency_ms": mean(latencies) if latencies else None,
            "warehouse_ms": warehouse_ms,
            "silver_ms": silver_ms,
            "silver_bytes": byte_count,
            "elapsed_ms": (perf_counter() - started) * 1000,
            "timestamp": now.isoformat(),
        }
        if publisher:
            publisher.send("validated", ((r["event_id"], encode(r)) for r in valid))
            publisher.send("dlq", ((r["failure_id"], encode(r)) for r in failed))
            publisher.send("metrics", ((counts["batch_key"], encode(metrics)),))
        snapshot(config, "core", metrics)
        database.finish(engine, counts["batch_key"], warehouse_ms, silver_ms, utc_now())

    return process


def windowed(frame, period, slide, watermark):
    frame = frame.withColumn("event_time", F.to_timestamp("event_time")).withWatermark(
        "event_time", watermark
    )
    dimensions = F.concat(
        F.array(F.struct(F.lit("source").alias("kind"), F.col("source").alias("label"))),
        F.transform(
            "matched_topics",
            lambda label: F.struct(F.lit("topic").alias("kind"), label.alias("label")),
        ),
    )
    expanded = frame.withColumn("dimension", F.explode(dimensions))
    return expanded.groupBy(F.window("event_time", period, slide), "dimension").agg(
        F.size(F.collect_set("event_id")).alias("event_count")
    )


def window_callback(engine, stream_id, name):
    def process(frame, _batch_id):
        rows = [
            {
                "stream_id": stream_id,
                "window_kind": name,
                "dimension": row.dimension.kind,
                "label": row.dimension.label,
                "window_start": datetime.fromtimestamp(row.start_us / 1_000_000, UTC),
                "window_end": datetime.fromtimestamp(row.end_us / 1_000_000, UTC),
                "event_count": row.event_count,
            }
            for row in frame.select(
                "dimension",
                "event_count",
                F.unix_micros("window.start").alias("start_us"),
                F.unix_micros("window.end").alias("end_us"),
            ).toLocalIterator()
        ]
        if rows:
            database.store_windows(engine, rows)

    return process


def start_query(frame, config, name, callback, once=False, output="append"):
    writer = (
        frame.writeStream.queryName(name)
        .outputMode(output)
        .option("checkpointLocation", config.checkpoint(name).resolve().as_uri())
        .foreachBatch(callback)
    )
    return (
        writer.trigger(availableNow=True) if once else writer.trigger(processingTime=config.trigger)
    ).start()


def run(
    config,
    engine,
    offline: Path | None = None,
    once: bool = False,
    enable_windows: bool = True,
    replay: bool = False,
):
    spark = session(config, kafka=offline is None)
    from livelens.streaming.commands import status_file

    queries = []
    token = uuid4().hex
    runner = {"status": "running", "pid": os.getpid(), "token": token}
    snapshot(config, "runner", runner)
    stopping = False
    previous = {}

    reported = {}

    def report_progress(query):
        for progress in query.recentProgress:
            identity = (progress["timestamp"], progress["batchId"], progress["numInputRows"])
            if identity <= reported.get(query.name, ("", -1, -1)):
                continue
            snapshot(config, f"progress-{query.name}", progress)
            dropped = sum(
                op.get("numRowsDroppedByWatermark", 0) for op in progress.get("stateOperators", [])
            )
            if dropped:
                snapshot(config, f"watermark-drops-{query.name}", progress)
            reported[query.name] = identity

    def stop(*_):
        nonlocal stopping
        stopping = True

    for sig in (signal.SIGINT, signal.SIGTERM):
        previous[sig] = signal.signal(sig, stop)
    try:
        if offline is not None:
            raw = (
                spark.readStream.schema(FILE_SCHEMA)
                .option("maxFilesPerTrigger", 1)
                .json(str(offline.resolve()))
            )
        else:
            raw = kafka_source(spark, config, ["replay"] if replay else ["raw"])
        core_name = "replay-core" if replay else "core"
        queries.append(
            start_query(
                project(raw),
                config,
                core_name,
                core_callback(
                    config,
                    engine,
                    None if offline else Publisher(config),
                    stream_identity(config, core_name),
                ),
                once,
            )
        )
        if enable_windows and offline is None:
            validated = (
                kafka_source(spark, config, ["validated"])
                .select(
                    F.from_json(
                        "value",
                        "event_id STRING, source STRING, event_time STRING, "
                        "matched_topics ARRAY<STRING>",
                    ).alias("data")
                )
                .select("data.*")
            )
            for name, (period, slide) in WINDOWS.items():
                identity = stream_identity(config, name)
                queries.append(
                    start_query(
                        windowed(validated, period, slide, config.watermark),
                        config,
                        name,
                        window_callback(engine, identity, name),
                        once,
                        output="update",
                    )
                )
        while any(query.isActive for query in queries) and not stopping:
            request = status_file(config, "stop")
            if (
                request.is_file()
                and json.loads(request.read_text(encoding="utf-8")).get("token") == token
            ):
                break
            if spark.streams.awaitAnyTermination(2):
                # For AvailableNow several queries may still be finishing their own offsets.
                for query in queries:
                    if query.isActive and not stopping:
                        query.awaitTermination(2)
            for query in queries:
                report_progress(query)
                if query.exception():
                    raise RuntimeError(f"Streaming query {query.name} failed")
        for query in queries:
            report_progress(query)
    finally:
        for query in queries:
            if query.isActive:
                query.stop()
        spark.stop()
        snapshot(config, "runner", {**runner, "status": "stopped"})
        for sig, handler in previous.items():
            signal.signal(sig, handler)
