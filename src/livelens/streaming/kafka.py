"""Acknowledged publication and diagnostic Kafka access."""

from __future__ import annotations

import json
import logging
import time
from collections.abc import Iterable, Iterator
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from confluent_kafka import Consumer
    from confluent_kafka.admin import AdminClient
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

from livelens.schema import Event, digest, utc_now
from livelens.streaming.config import StreamSettings

log = logging.getLogger("livelens")
TOPICS = ("raw", "validated", "dlq", "metrics", "replay")
MAX_DLQ_ATTEMPTS = 2


class Envelope(BaseModel):
    model_config = ConfigDict(extra="ignore")
    envelope_version: str = Field("1.0", pattern=r"^1\.0$")
    correlation_id: str = Field(min_length=1, max_length=128)
    run_id: str = Field(min_length=1, max_length=128)
    produced_at: AwareDatetime
    replay_attempt: int = Field(0, ge=0, le=MAX_DLQ_ATTEMPTS)
    event: Event


def encode(data: dict) -> bytes:
    return json.dumps(data, ensure_ascii=True, separators=(",", ":"), default=str).encode()


def envelope(event: Event, run_id: str, attempt: int = 0) -> dict:
    return Envelope(
        correlation_id=event.event_id,
        run_id=run_id,
        produced_at=utc_now(),
        event=event,
        replay_attempt=attempt,
    ).model_dump(mode="json")


class Publisher:
    def __init__(self, config: StreamSettings, producer=None):
        if producer is None:
            try:
                from confluent_kafka import Producer
            except ImportError as exc:
                raise RuntimeError(
                    "Kafka client failed to load. Use a compatible Linux or WSL runtime."
                ) from exc

        self.config = config
        self.producer = (
            producer
            if producer is not None
            else Producer(
                {
                    "bootstrap.servers": config.bootstrap,
                    "enable.idempotence": True,
                    "acks": "all",
                    "message.send.max.retries": 7,
                    "retry.backoff.ms": 100,
                    "retry.backoff.max.ms": 1000,
                    "request.timeout.ms": min(4500, config.timeout_ms - 500),
                    "message.timeout.ms": config.timeout_ms,
                    "batch.num.messages": config.batch_messages,
                    "linger.ms": 10,
                    "compression.type": "zstd",
                    "partitioner": "murmur2_random",
                    "log_level": 2,
                }
            )
        )
        self.delivered = 0
        self.failed = 0

    def send(self, name: str, records: Iterable[tuple[str, bytes]]) -> int:
        errors = []
        before = self.delivered

        def delivered(error, message):
            if error is not None:
                self.failed += 1
                errors.append(error.code())
                return
            self.delivered += 1
            log.debug(
                "Kafka delivery acknowledged",
                extra={
                    "source": "kafka",
                    "operation": "deliver",
                    "event_id": message.key().decode(errors="replace") if message.key() else None,
                },
            )

        deadline = time.monotonic() + self.config.timeout_ms / 1000
        pending = 0
        try:
            for key, value in records:
                while True:
                    try:
                        self.producer.produce(
                            self.config.topic(name),
                            key=key.encode(),
                            value=value,
                            on_delivery=delivered,
                        )
                        pending += 1
                        self.producer.poll(0)
                        break
                    except BufferError as exc:
                        if time.monotonic() >= deadline:
                            raise RuntimeError("Kafka producer queue timed out") from exc
                        self.producer.poll(0.1)
        finally:
            outstanding = self.producer.flush(max(0, deadline - time.monotonic())) if pending else 0
        if outstanding or errors:
            log.warning(
                "Kafka delivery incomplete",
                extra={
                    "source": "kafka",
                    "operation": "deliver",
                    "error_category": "delivery_failure",
                },
            )
            raise RuntimeError(
                f"Kafka delivery incomplete ({len(errors)} failed, "
                f"{outstanding} unconfirmed). Pending ingestion can be resumed."
            )
        return self.delivered - before

    def publish_batch(self, batch: str, payload: dict) -> int:
        def records():
            # Use the persisted staging time so redispatch keeps the original envelope.
            stamp = payload.get("produced_at") or utc_now().isoformat()
            run_id = payload.get("run_id") or batch
            for item in payload["events"]:
                yield (
                    item["event_id"],
                    encode(
                        {
                            "envelope_version": "1.0",
                            "correlation_id": item["event_id"],
                            "run_id": run_id,
                            "produced_at": stamp,
                            "replay_attempt": 0,
                            "event": item,
                        }
                    ),
                )
            for index, failure in enumerate(payload["quarantine"]):
                identity = digest([batch, index])
                yield (
                    identity,
                    encode(
                        {
                            "envelope_version": "1.0",
                            "correlation_id": identity,
                            "run_id": run_id,
                            "produced_at": stamp,
                            "replay_attempt": 0,
                            "event": None,
                            "upstream_rejection": failure,
                        }
                    ),
                )

        return self.send("raw", records())


def admin(config: StreamSettings) -> AdminClient:
    from confluent_kafka.admin import AdminClient

    return AdminClient(
        {"bootstrap.servers": config.bootstrap, "socket.timeout.ms": config.timeout_ms}
    )


def ensure_topics(config: StreamSettings) -> list[dict]:
    from confluent_kafka import KafkaError, KafkaException
    from confluent_kafka.admin import NewTopic

    client = admin(config)
    names = {config.topic(name) for name in TOPICS}
    existing = client.list_topics(timeout=config.timeout_ms / 1000).topics
    creations = (
        client.create_topics(
            [
                NewTopic(
                    name,
                    num_partitions=config.partitions,
                    replication_factor=1,
                    config={
                        "retention.ms": str(config.retention_ms),
                        "message.timestamp.type": "LogAppendTime",
                    },
                )
                for name in sorted(names - existing.keys())
            ],
            request_timeout=config.timeout_ms / 1000,
        )
        if names - existing.keys()
        else {}
    )
    for future in creations.values():
        try:
            future.result()
        except KafkaException as exc:
            if exc.args[0].code() != KafkaError.TOPIC_ALREADY_EXISTS:
                raise
    return describe_topics(config)


def describe_topics(config: StreamSettings) -> list[dict]:
    topics = admin(config).list_topics(timeout=config.timeout_ms / 1000).topics
    return [
        {
            "topic": name,
            "partitions": len(topic.partitions),
            "replicas": {key: value.replicas for key, value in topic.partitions.items()},
        }
        for name, topic in sorted(topics.items())
        if name.startswith(config.prefix + ".") and topic.error is None
    ]


def diagnostic(config: StreamSettings, group: str, reset: str = "earliest") -> Consumer:
    from confluent_kafka import Consumer

    return Consumer(
        {
            "bootstrap.servers": config.bootstrap,
            "group.id": group,
            "auto.offset.reset": reset,
            "enable.auto.commit": False,
            "enable.auto.offset.store": False,
        }
    )


def messages(consumer: Consumer, topic: str, limit: int, seconds: float) -> Iterator:
    from confluent_kafka import KafkaException

    consumer.subscribe([topic])
    deadline = time.monotonic() + seconds
    for _ in range(limit):
        while (remaining := deadline - time.monotonic()) > 0:
            message = consumer.poll(min(0.5, remaining))
            if message is not None:
                if message.error():
                    raise KafkaException(message.error())
                yield message
                break
        else:
            return


def lag(config: StreamSettings, name: str, group: str) -> list[dict]:
    from confluent_kafka import TopicPartition

    topic = config.topic(name)
    consumer = diagnostic(config, group)
    try:
        metadata = consumer.list_topics(timeout=config.timeout_ms / 1000).topics.get(topic)
        if metadata is None or metadata.error:
            raise ValueError("Topic is unavailable")
        positions = [TopicPartition(topic, partition) for partition in metadata.partitions]
        committed = consumer.committed(positions, timeout=config.timeout_ms / 1000)
        rows = []
        for pos in committed:
            low, high = consumer.get_watermark_offsets(pos, timeout=config.timeout_ms / 1000)
            rows.append(
                {
                    "partition": pos.partition,
                    "earliest": low,
                    "end": high,
                    "committed": pos.offset if pos.offset >= 0 else None,
                    "lag": max(0, high - pos.offset) if pos.offset >= 0 else None,
                }
            )
        return rows
    finally:
        consumer.close()
