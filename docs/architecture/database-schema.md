# PostgreSQL warehouse schema

```mermaid
erDiagram
  DIM_SOURCE ||--o{ FACT_EVENTS : source
  DIM_DATE ||--o{ FACT_EVENTS : event_day
  DIM_TOPIC ||--o{ BRIDGE_EVENT_TOPICS : topic
  FACT_EVENTS ||--o{ BRIDGE_EVENT_TOPICS : event_id
  PIPELINE_PROCESSING_RUNS ||--o{ FACT_EVENTS : claimed_in
  PIPELINE_PROCESSING_RUNS ||--o{ PIPELINE_RECEIPTS : processed_in
  PIPELINE_PROCESSING_RUNS ||--o{ PIPELINE_ERROR_EVENTS : rejected_in
  FACT_EVENT_VOLUME_WINDOWS {
    text stream_id PK
    text window_kind PK
    text dimension PK
    text label PK
    timestamptz window_start PK
    bigint event_count
  }
```

| Table | Grain and role |
| --- | --- |
| `dim_source`, `dim_topic`, `dim_date` | One row per source, canonical label or UTC date |
| `fact_events` | One first accepted record per event ID. A second unique constraint protects source and source record ID. |
| `bridge_event_topics` | One link per event and topic, with foreign keys on both sides |
| `fact_event_volume_windows` | One count per query identity, window kind, dimension, label and window start |
| `pipeline_processing_runs` | One row per checkpoint identity and batch ID, including completion after sinks acknowledge |
| `pipeline_receipts` | One physical topic, partition and offset, classified as accepted, duplicate or rejected |
| `pipeline_error_events` | One failure identity derived from the physical broker coordinates |

Alembic creates all tables, constraints and indexes. PostgreSQL stores aware times as `timestamptz`. The canonical event remains nested within the JSON body. Indexes cover publication and ingestion time, source/event time, batch lookups, receipt event and run labels, and reverse topic traversal. The primary-key B-tree supports event ID lookup and ordered retrieval. Check selectivity with `EXPLAIN (ANALYZE, BUFFERS)` before adding an index. Every extra index takes space and adds write work.

The Spark driver processes bounded micro-batches. A SQLAlchemy transaction claims the batch and performs batched `INSERT ... ON CONFLICT` statements, preserving dimensions, facts, topic bridges and receipts together. Spark's distributed JDBC writer cannot provide that one cross-table transaction. The pinned JDBC driver remains available for Spark reads, while the project analytics CLI uses PostgreSQL directly. [PostgreSQL INSERT reference](https://www.postgresql.org/docs/16/sql-insert.html)
