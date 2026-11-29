"""Boundaries exercised without services, plus opt-in integration tests."""

import json
import os
from datetime import timedelta
from types import SimpleNamespace
from uuid import uuid4

import pytest
import sqlalchemy as sa

from livelens.config import Settings
from livelens.connectors import simulate
from livelens.engine import Engine
from livelens.schema import Event, normalize, utc_now
from livelens.streaming import database
from livelens.streaming.config import StreamSettings, database_url
from livelens.streaming.kafka import Envelope, Publisher, encode, envelope
from livelens.streaming.silver import Silver, reconcile
from livelens.streaming.spark import classify, project, session, windowed


def fixture(seed=7):
    record = next(simulate(1, seed, "normal", ["Technology"]))
    return normalize("simulator", record, {"Technology": ["technology"]})


def raw(value, offset=0, topic="test.events.raw.v1"):
    return SimpleNamespace(
        value=value,
        topic=topic,
        partition=0,
        offset=offset,
        arrival_us=int(utc_now().timestamp() * 1_000_000),
        clean_title="Clean title",
        clean_content="Clean content",
        clean_topics=["Technology"],
    )


class FakeProducer:
    def __init__(self, outcome=None, outstanding=0, full_once=False):
        self.outcome = outcome
        self.outstanding = outstanding
        self.full_once = full_once
        self.sent = []

    def produce(self, topic, **kwargs):
        if self.full_once:
            self.full_once = False
            raise BufferError
        self.sent.append((topic, kwargs["key"], kwargs["value"]))
        kwargs["on_delivery"](self.outcome, SimpleNamespace(key=lambda: kwargs["key"]))

    def poll(self, _):
        return 0

    def flush(self, _):
        return self.outstanding


def test_publish_confirms_key_and_version():
    event = fixture()
    fake = FakeProducer(full_once=True)
    publisher = Publisher(StreamSettings(), fake)
    assert publisher.send("raw", [(event.event_id, encode(envelope(event, "demo")))]) == 1
    name, key, body = fake.sent[0]
    assert name == "livelens.events.raw.v1"
    assert key == event.event_id.encode()
    assert Envelope.model_validate_json(body).event == event
    wrapped = envelope(event, "demo") | {"possible_future_field": "optional"}
    assert Envelope.model_validate(wrapped).event == event


@pytest.mark.parametrize(
    "fake",
    [
        FakeProducer(outcome=SimpleNamespace(code=lambda: 9)),
        FakeProducer(outstanding=1),
    ],
)
def test_unconfirmed_publish_raises(fake):
    with pytest.raises(RuntimeError, match="incomplete"):
        Publisher(StreamSettings(), fake).send("raw", [("abc", b"{}")])


def test_kafka_failure_keeps_archived_outbox(tmp_path):
    config = Settings(data_dir=tmp_path)
    setup = StreamSettings()
    failed = Publisher(setup, FakeProducer(outstanding=1))
    first = Engine(config, {}, {}, publisher=failed, publisher_target="test", run_id="original")
    with pytest.raises(RuntimeError, match="incomplete"):
        first.process("simulator", simulate(1, 7, "normal", ["Technology"]))
    assert first.state.summary()["pending_batches"] == 1
    offline = Engine(config, {}, {})
    offline.recover()
    assert offline.state.summary()["pending_batches"] == 1
    fake = FakeProducer()
    retry = Engine(config, {}, {}, publisher=Publisher(setup, fake), publisher_target="test")
    retry.recover()
    assert retry.metrics["kafka_delivered"] == 1
    assert Envelope.model_validate_json(fake.sent[0][2]).run_id == "original"
    assert retry.state.summary()["pending_batches"] == 0
    assert len(list(tmp_path.glob("bronze/**/*.parquet"))) == 1


def test_classification_current_legacy_malformed_and_future():
    event = fixture()
    run = "exam"
    now = utc_now()
    accepted = classify(raw(json.dumps(envelope(event, run))), "s", now)["value"]
    assert accepted["title"] == "Clean title"
    assert accepted["run_id"] == run
    assert Event.model_validate(accepted["json"]["event"]) == event
    legacy = classify(raw(event.model_dump_json()), "s", now)
    assert legacy["valid"]
    broken = classify(raw("{"), "s", now)
    assert broken["value"]["category"] == "malformed_json"
    missing_time = event.model_copy(update={"published_at": None})
    accepted = classify(raw(missing_time.model_dump_json()), "s", now)
    assert accepted["value"]["event_time_basis"] == "ingestion"
    future = event.model_copy(update={"published_at": now + timedelta(hours=1)})
    rejected = classify(raw(future.model_dump_json()), "s", now)
    assert rejected["value"]["category"] == "future_timestamp"


def exercise_transaction(engine, tmp_path):
    identity = uuid4()
    run_id = identity.hex
    config = StreamSettings(root=tmp_path, prefix=f"test-{run_id}")
    kafka_topic = config.topic("raw")
    first = fixture(identity.int % 2**63)
    now = utc_now()
    original = json.dumps(envelope(first, run_id))
    silver = Silver(config)
    classified = [
        classify(raw(original, 0, kafka_topic), run_id, now),
        classify(raw(original, 1, kafka_topic), run_id, now),
        classify(raw("{", 2, kafka_topic), run_id, now),
    ]
    metrics, good, bad = database.store_batch(engine, run_id, 1, classified)
    assert (metrics["accepted_count"], metrics["duplicate_count"], metrics["rejected_count"]) == (
        1,
        1,
        1,
    )
    retry_metrics, retry_good, retry_bad = database.store_batch(engine, run_id, 1, classified)
    assert (metrics, good, bad) == (retry_metrics, retry_good, retry_bad)
    silver.write(metrics["batch_key"], good)
    silver.write(metrics["batch_key"], good)
    database.finish(engine, metrics["batch_key"], 10, 5, now)
    integrity = reconcile(engine, silver, run_id, 2)
    assert integrity["ok"] and integrity["silver_events"] == 1
    assert not reconcile(engine, silver, run_id, 3)["ok"]
    with database.read(engine) as conn:
        facts = database.events
        stored = (
            sa.select(sa.func.count()).select_from(facts).where(facts.c.event_id == first.event_id)
        )
        assert conn.execute(stored).scalar_one() == 1


def test_warehouse_transactions_and_silver(tmp_path):
    engine = database.create_engine(sa.URL.create("sqlite", database=str(tmp_path / "test.db")))
    try:
        database.migrate(engine)
        database.migrate(engine)
        exercise_transaction(engine, tmp_path)
    finally:
        engine.dispose()


def test_replay_reads_existing_parquet_jsonl(tmp_path):
    from livelens.streaming.replay import archived_events

    engine = Engine(Settings(data_dir=tmp_path), {}, {})
    engine.process("simulator", simulate(1, 19, "normal", ["Technology"]))
    folder = tmp_path / "bronze"
    read = Event.model_validate(next(archived_events(folder)))
    parquet = Event.model_validate(next(archived_events(next(folder.rglob("*.parquet")))))
    assert read == parquet


@pytest.mark.spark
def test_spark_native_projection_and_windows():
    if os.getenv("LIVELENS_TEST_SPARK") != "1":
        pytest.skip("Enable Java-backed Spark integration explicitly")
    spark = session(StreamSettings(master="local[1]"), kafka=False)
    try:
        sample = fixture()
        now = utc_now()
        frame = spark.createDataFrame(
            [(encode(envelope(sample, "spark-test")).decode(), "topic", 0, 0, now)],
            "value STRING, topic STRING, partition INT, offset LONG, timestamp TIMESTAMP",
        )
        result = classify(project(frame).first(), "identity", now)
        assert result["valid"] and result["value"]["source"] == "simulator"
        data = {
            "event_id": "sample",
            "source": "simulator",
            "event_time": "2026-11-29T05:01:00Z",
            "matched_topics": ["Technology"],
        }
        base = spark.createDataFrame([data, data])
        windows = windowed(base, "1 minute", "1 minute", "10 minutes").collect()
        assert len(windows) == 2 and {row.event_count for row in windows} == {1}
    finally:
        spark.stop()


@pytest.mark.kafka
def test_kafka_integration(tmp_path):
    if os.getenv("LIVELENS_TEST_PHASE2_STACK") != "1":
        pytest.skip("Enable an isolated Kafka test broker explicitly")
    from uuid import uuid4

    from livelens.streaming.config import settings
    from livelens.streaming.kafka import diagnostic, ensure_topics, messages

    config = settings().model_copy(update={"root": tmp_path, "prefix": f"test-{uuid4().hex[:12]}"})
    assert len(ensure_topics(config)) == 5
    event = fixture()
    assert Publisher(config).send("raw", [(event.event_id, encode(envelope(event, "test")))]) == 1
    for group in ("a", "b"):
        consumer = diagnostic(config, f"{config.prefix}-{group}")
        try:
            first = next(messages(consumer, config.topic("raw"), 1, 15))
            assert first.key().decode() == event.event_id
        finally:
            consumer.close()

    from time import monotonic

    members = [diagnostic(config, f"{config.prefix}-shared") for _ in range(2)]
    try:
        for consumer in members:
            consumer.subscribe([config.topic("raw")])
        deadline = monotonic() + 20
        assignments = []
        while monotonic() < deadline:
            for consumer in members:
                consumer.poll(0.15)
            assignments = [
                {item.partition for item in consumer.assignment()} for consumer in members
            ]
            if (
                all(assignments)
                and assignments[0].isdisjoint(assignments[1])
                and len(assignments[0] | assignments[1]) == config.partitions
            ):
                break
        assert all(assignments) and assignments[0].isdisjoint(assignments[1])
        assert len(assignments[0] | assignments[1]) == config.partitions
    finally:
        for consumer in members:
            consumer.close()


@pytest.mark.postgres
def test_postgres_integration(tmp_path):
    if os.getenv("LIVELENS_TEST_PHASE2_STACK") != "1":
        pytest.skip("Enable an isolated PostgreSQL test database explicitly")
    engine = database.create_engine(database_url())
    try:
        database.migrate(engine)
        exercise_transaction(engine, tmp_path)
    finally:
        engine.dispose()
