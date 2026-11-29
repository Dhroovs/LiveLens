# ADR 0003 streaming delivery and warehouse choices

| Decision | Rationale and trade-off |
| --- | --- |
| Single broker with KRaft | Keeps the development stack small. Replication factor one cannot tolerate broker loss. |
| Event ID partition key | Keeps updates for one identity on one partition and balances disparate events. Global ordering is unavailable. |
| Durable Phase 1 outbox plus acknowledged publication | Retains payload on outage. Redispatch across producer sessions can generate new Kafka offsets for the same event. |
| Separate persistent Spark checkpoints | Core, replay and each window have independent offsets and state. Give incompatible queries new checkpoints explicitly. |
| Ten-minute event-time watermark | Bounds time-state retention. Very late arrivals can be excluded from windows while remaining available in Silver. |
| Partitioned plain Parquet | Portable to Spark and PyArrow and simple to reconcile. Requires external compaction and lifecycle management at higher volume. |
| PostgreSQL fact and bridge | Gives relational integrity and an auditable serving model. One event can match multiple topics without duplicated facts. |
| Transactional first-seen upsert | Preserves the first accepted representation, reserves a recoverable micro-batch, and makes repeats inexpensive. |
| Isolated replay topic | Keeps replay opt-in and limits accidental production backfills. Intentional duplicates are reconciled by event identity. |
| Containers with local Spark | Resource-limits the developer stack and removes Windows-specific Hadoop setup. Native Linux is a supported alternate execution path. |
