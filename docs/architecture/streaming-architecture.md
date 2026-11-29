# Streaming architecture

```mermaid
flowchart LR
  A[Phase 1 source adapters] --> B[Validate and stage in SQLite]
  B --> C[Bronze and Phase 1 quarantine]
  B --> D[Kafka producer and delivery callbacks]
  D --> E[Raw Kafka topic with three partitions]
  E --> F[Spark core micro batches]
  G[Bronze or retained Kafka replay] --> H[Isolated replay topic]
  H --> F
  F --> I[PostgreSQL facts and physical offset receipts]
  F --> J[Partitioned Silver Parquet]
  F --> K[Validated Kafka topic]
  F --> L[DLQ and JSONL quarantine]
  F --> M[Pipeline metrics topic]
  K --> N[Three event time window queries]
  N --> I
  K -.-> O[Phase 3 inference consumer]
```

```mermaid
sequenceDiagram
  participant P as Phase 1 outbox
  participant K as Kafka
  participant S as Spark
  participant W as Warehouse
  participant L as Silver
  P->>K: Publish with event ID key
  K-->>P: Delivery callback
  S->>K: Read offsets from checkpoint
  S->>W: Claim batch and transact facts and receipts
  S->>L: Write deterministic batch files
  S->>K: Acknowledge validated, DLQ and metrics outputs
  S->>W: Mark batch complete
  Note over S: Spark advances checkpoint after callback succeeds
```

A new namespace has three partitions per topic, replication factor one and 72-hour broker retention by default. The key uses the immutable event identity and Java-compatible Murmur2 hashing in the Python producer. Kafka orders records within one partition. An independent group sees the same offsets, and members of the same group divide partitions. Spark manages offsets through its checkpoint. A diagnostic consumer group lag figure measures the named group only.

| Topic suffix | Payload and role |
| --- | --- |
| `events.raw.v1` | Wrapped canonical event, legacy bare event, or a redacted upstream rejection. Bronze remains the archive of record. |
| `events.validated.v1` | Silver projection with original canonical event, correlation, times and Kafka lineage. Windows and future enrichment consume this topic. |
| `events.dlq.v1` | Failure ID, input offset, reason, stage and capped synthetic payload where safe. |
| `metrics.pipeline.v1` | Observed micro-batch counts, durations and latency statistics, keyed by batch. |
| `events.replay.v1` | Explicit historical or corrected-event input, consumed by the replay core checkpoint. |

The [envelope JSON Schema](stream-envelope.schema.json) wraps the original Event v1.0 without changing its fields. The [valid example](../../data/samples/stream-valid-event.json), [invalid example](../../data/samples/stream-invalid-event.json), and [additive envelope example](../../data/samples/stream-compatible-event.json) show strict event validation and backward-compatible optional envelope metadata.

All names use the configured namespace. A cold rewind needs a different checkpoint identity, and a live namespace must never share state with a new Kafka cluster that reuses offsets. The Bronze archive supports source retention beyond Kafka's bounded replay horizon. Single-broker KRaft uses an embedded controller and has no broker-level failover.

[Apache Kafka Docker documentation](https://kafka.apache.org/44/getting-started/docker/) · [Spark Kafka integration](https://spark.apache.org/docs/4.3.0/structured-streaming-kafka-integration.html)
