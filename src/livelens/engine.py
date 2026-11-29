"""Validate records, quarantine failures and coordinate bounded source polling."""

import json
import logging
from collections import Counter
from collections.abc import Iterable
from concurrent.futures import ThreadPoolExecutor
from itertools import islice
from threading import Event
from time import monotonic, perf_counter
from typing import Protocol
from uuid import uuid4

from pydantic import ValidationError

from livelens.config import Settings, SourceSettings
from livelens.connectors import HTTP, RSS, Connector, HackerNews, Reddit, Unavailable
from livelens.schema import Event as LensEvent
from livelens.schema import normalize, utc_now
from livelens.state import State
from livelens.storage import LocalSink, ObjectSink, publish

log = logging.getLogger("livelens")


class BatchPublisher(Protocol):
    def publish_batch(self, batch: str, payload: dict) -> int: ...


class Engine:
    def __init__(
        self,
        settings: Settings,
        sources: dict[str, SourceSettings],
        topics: dict[str, list[str]],
        *,
        publisher: BatchPublisher | None = None,
        publisher_target: str = "",
        run_id: str = "",
    ):
        self.settings = settings
        self.sources = sources
        self.topics = topics
        self.stop = Event()
        self.metrics = Counter()
        self.latencies: list[float] = []
        self.durable_latencies: list[float] = []
        self.sink = (
            LocalSink(settings.data_dir)
            if settings.storage == "local"
            else ObjectSink(settings.timeout)
        )
        endpoint = getattr(getattr(self.sink, "client", None), "meta", None)
        self.target = "local" if endpoint is None else f"{endpoint.endpoint_url}/{self.sink.bucket}"
        # Keep the deduplication ledger independent for each output destination.
        from livelens.schema import digest

        state_root = (
            settings.data_dir
            if endpoint is None
            else settings.data_dir / "object-state" / digest(self.target)
        )
        self.state = State(state_root)
        self.publisher = publisher
        self.run_id = run_id or uuid4().hex
        if publisher is not None:
            self.target += ":kafka:" + digest(publisher_target)

    def recover(self):
        try:
            size, writes, accepted = self.state.flush(self.target, self.publish_batch)
        except Exception:
            self.metrics["storage_failures"] += 1
            raise
        self.metrics.update(bytes_written=size, storage_writes=writes, accepted=accepted)

    def publish_batch(self, batch: str, payload: dict) -> tuple[int, int]:
        size, writes = publish(self.sink, batch, payload)
        if self.publisher is not None:
            try:
                self.metrics["kafka_delivered"] += self.publisher.publish_batch(batch, payload)
            except Exception:
                self.metrics["kafka_delivery_failures"] += 1
                raise
        return size, writes

    def process(
        self,
        source: str,
        records: Iterable,
        *,
        replay: bool = False,
        filter_topics: bool = False,
        profile: bool = False,
    ) -> None:
        started = perf_counter()
        self.recover()
        iterator = iter(records)
        while batch := list(islice(iterator, self.settings.batch_size)):
            stamp = utc_now()
            record_starts = []
            payload = {
                "source": source,
                "date": stamp.date().isoformat(),
                "events": [],
                "quarantine": [],
                "raw": [],
            }
            if self.publisher is not None:
                payload.update(run_id=self.run_id, produced_at=stamp.isoformat())
            for original in batch:
                if profile:
                    record_started = perf_counter()
                    record_starts.append(record_started)
                self.metrics["fetched"] += 1
                record = original
                try:
                    if isinstance(record, str):
                        record = json.loads(record)
                    if not isinstance(record, dict):
                        raise TypeError("Expected an object")
                    snapshot = record.get("public_snapshot")
                    if replay:
                        event = LensEvent.model_validate(record)
                        if event.source != source:
                            raise ValueError("Replay source does not match record source")
                    else:
                        event = normalize(
                            source,
                            {k: v for k, v in record.items() if k != "public_snapshot"},
                            self.topics,
                        )
                    if snapshot is not None:
                        payload["raw"].append(
                            {
                                "observed_at": stamp.isoformat(),
                                "event_id": event.event_id,
                                "payload": snapshot,
                            }
                        )
                    if filter_topics and not event.matched_topics:
                        self.metrics["filtered"] += 1
                        continue
                    payload["events"].append(event.model_dump(mode="json"))
                    if event.published_at:
                        self.metrics["publication_delay_samples"] += 1
                        self.metrics["publication_delay_seconds"] += (
                            event.ingested_at - event.published_at
                        ).total_seconds()
                except (ValueError, TypeError) as exc:
                    self.metrics["rejected"] += 1
                    category = (
                        "simulated_outage"
                        if isinstance(record, dict) and record.get("simulated_outage")
                        else type(exc).__name__
                    )
                    reason = (
                        str(
                            exc.errors(
                                include_input=False, include_context=False, include_url=False
                            )
                        )
                        if isinstance(exc, ValidationError)
                        else str(exc)
                    )
                    safe_payload = (
                        original
                        if source == "simulator" and not replay
                        else {"source_record_id": record.get("source_record_id")}
                        if isinstance(record, dict)
                        else None
                    )
                    payload["quarantine"].append(
                        {
                            "rejected_at": stamp.isoformat(),
                            "source": source,
                            "error_category": category,
                            "reason": reason[:1200],
                            "original_payload": safe_payload,
                            "is_synthetic": source == "simulator",
                        }
                    )
                finally:
                    if profile:
                        self.latencies.append((perf_counter() - record_started) * 1000)
            self.metrics["duplicates"] += self.state.stage(self.target, payload)
            self.recover()
            if profile:
                published = perf_counter()
                self.durable_latencies.extend((published - t) * 1000 for t in record_starts)
        self.metrics["processing_seconds"] += perf_counter() - started
        log.info(
            "Batch stream processed",
            extra={
                "source": source,
                "operation": "process",
                "duration_ms": round((perf_counter() - started) * 1000, 2),
            },
        )

    def poll(self, selected: list[str], continuous: bool) -> int:
        adapters: dict[str, type[Connector]] = {
            "hackernews": HackerNews,
            "rss": RSS,
            "reddit": Reddit,
        }

        def fetch(source):
            retries = 0

            def on_retry(status):
                nonlocal retries
                retries += 1
                log.warning(
                    "Retrying source",
                    extra={
                        "source": source,
                        "operation": "retry",
                        "error_category": str(status or "network"),
                    },
                )

            http = HTTP(self.settings.timeout, self.settings.attempts, self.stop, on_retry)
            config = self.sources[source]
            try:
                result = adapters[source](http, config).poll(self.state.checkpoint(source))
                return result, retries, None, http.retry_deadline
            except Exception as exc:  # noqa: BLE001 - isolate failures at the source boundary
                category = str(exc) if isinstance(exc, Unavailable) else type(exc).__name__
                return None, retries, category, http.retry_deadline

        self.recover()
        due = dict.fromkeys(selected, 0.0)
        failures = 0
        with ThreadPoolExecutor(max_workers=self.settings.workers) as pool:
            while due and not self.stop.is_set():
                active = [source for source, deadline in due.items() if monotonic() >= deadline]
                for source, result in zip(active, pool.map(fetch, active), strict=True):
                    output, retries, error, retry_deadline = result
                    self.metrics["retries"] += retries
                    try:
                        if error:
                            raise Unavailable(error)
                        records, checkpoint = output
                        self.process(
                            source, records, filter_topics=self.sources[source].filter_topics
                        )
                        self.state.status(source, True, checkpoint)
                    except Exception as exc:  # noqa: BLE001 - isolate failures at the source boundary
                        self.state.status(source, False)
                        failures += 1
                        log.warning(
                            "Source cycle failed",
                            extra={
                                "source": source,
                                "operation": "poll",
                                "error_category": str(exc)
                                if isinstance(exc, Unavailable)
                                else type(exc).__name__,
                            },
                        )
                    if continuous:
                        due[source] = max(
                            monotonic() + self.sources[source].interval, retry_deadline
                        )
                    else:
                        del due[source]
                if due:
                    self.stop.wait(min(30, max(0, min(due.values()) - monotonic())))
        return failures
