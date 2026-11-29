# Phase 2 handoff

Phase 1 delivers connectors, Event v1.0, topic matching, quarantine, local JSONL and Parquet, a MinIO-compatible backend, a deduplication ledger and CLI replay. See the [verification report](../../reports/phase1/COMPLETION_REPORT.md) for tested environments.

1. Read `schema.py` and `docs/architecture/event.schema.json`. Use the stable event ID as a Kafka message key and preserve both event timestamps. Plan source and topic partitioning against consumer needs.
2. Introduce an event-level publisher adjacent to the existing `EventSink` artifact interface in `storage.py`. Keep file manifests and broker acknowledgements distinct. Persist staged payloads until Kafka has acknowledged them.
3. Exercise the simulator through Kafka. Check malformed data, duplicated messages, broker outages, replay and offset recovery before adding live publishers.
4. Consume Event v1.0 with PySpark Structured Streaming. Use explicit schemas and a dedicated checkpoint location, track event-time lag and choose watermarks from observed lateness before setting a deduplication window.
5. Design a normalized Silver output and reconcile test input IDs across broker, Spark and storage. Preserve a synthetic marker and document failure and replay behavior.

The current ledger is local, recent source windows are bounded, and local/S3 publication does not atomically expose multiple artifacts. Phase 2 should verify broker delivery and consumer semantics independently.
