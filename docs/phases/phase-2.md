# Phase 2 real-time streaming and data engineering

Phase 2 preserves the Phase 1 connectors, Event v1.0, and local or MinIO Bronze paths. The optional Kafka sink publishes only after reserving a durable Phase 1 batch. The Spark core processes Kafka partitions in bounded micro-batches, writes a PostgreSQL receipt for each physical message and stores one Silver row per event identity.

| File | Main responsibilities |
| --- | --- |
| `src/livelens/engine.py`, `state.py` | Shared archive and durable outbox. Kafka acknowledgement completes the combined publication. |
| `streaming/kafka.py` | Envelope, idempotent producer, callbacks, topic initialization and diagnostic consumer |
| `streaming/spark.py` | Kafka source, native parsing and projections, canonical validation, run status and three window queries |
| `streaming/database.py`, `migrations/` | Dimensions, facts, receipts, batch completion, bounded retries and Alembic |
| `streaming/silver.py` | Typed Parquet, atomic local write or optional MinIO and reconciliation |
| `streaming/replay.py` | Bounded archive and Kafka replay, corrected DLQ data and retry ledger |
| `streaming/commands.py`, `benchmark.py` | Support CLI, health, lineage, benchmark and measured completion |
| `sql/analytics/queries.sql` | Numbered PostgreSQL analytics catalogue |

## Run the stack

Use Python 3.13 and install `requirements-phase2.txt` in the project virtual environment. Copy `.env.example` to `.env`, then set a development password for PostgreSQL. The full profile additionally needs MinIO credentials. Default host services bind on loopback.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-phase2.txt
.\.venv\Scripts\python.exe -m pip install --no-deps -e .
docker compose --profile core up -d --wait kafka postgres
.\.venv\Scripts\python.exe -m livelens.cli kafka init
.\.venv\Scripts\python.exe -m livelens.cli database migrate
docker compose --profile streaming up -d spark
```

The streaming profile starts Spark with the healthy broker and database. For the full profile, add `minio` and `kafka-ui` to the service list. Enable the MinIO Silver backend by setting `LIVELENS_STREAM_SILVER_BUCKET`. Otherwise Spark writes under `data/streaming/silver/`. Kafka UI is on `127.0.0.1:8080` and Spark UI is on `127.0.0.1:4040` when the respective services are running. Docker Desktop needs roughly 6 GiB for Core plus Streaming and additional headroom for Full. Native Linux requires Java 17, 21 or 25 and a working loopback broker/database. Native Windows requires a permitted native Kafka client and a Hadoop-capable environment. WSL or the Spark container is preferred on Windows.

```powershell
.\.venv\Scripts\python.exe scripts/phase2_demo.py
.\.venv\Scripts\python.exe -m livelens.cli stream status
docker compose --profile streaming stop spark kafka postgres
```

The demo creates a namespace and checkpoint directory per invocation and preserves the services and volume data. PowerShell helpers are in `scripts/phase2-infra.ps1`. Shell startup policies vary, so direct Docker commands are also provided. Use `docker compose exec -T postgres pg_dump -U livelens -Fc livelens -f /tmp/livelens.dump` and `docker compose cp postgres:/tmp/livelens.dump ./livelens.dump` for a development backup. Copy it to a controlled location. Restore with `pg_restore` into a new empty database and verify counts before switching consumers.

The broker outage probe is reproducible with `python scripts/phase2_kafka_outage.py`. It starts and stops a dedicated Docker project on a dynamically chosen loopback port, leaving existing services and data intact. Use `python scripts/phase2-offline.py` with Java and PySpark for a file-to-SQLite/Silver checkpoint demonstration without Kafka or PostgreSQL.

## Daily operations

| Goal | Command prefixed with `livelens` |
| --- | --- |
| Confirm versions, topics and PostgreSQL | `doctor --phase2` |
| List topics or inspect on an independent group | `kafka topics`, `kafka inspect --topic raw --group practice-a --limit 5` |
| Measure committed offsets of an ordinary group | `kafka lag --group practice-a` |
| Publish approved live records or fixtures | `ingest --sink kafka --source all --once`, `simulate --sink kafka --count 100 --scenario malformed --run-id practice` |
| Start, inspect or gracefully stop native Spark | `stream start`, `stream status`, `stream stop` |
| List and investigate analytics data | `database stats`, `database sql --query 11`, `lineage EVENT_ID` |
| Inspect or retry corrected input | `dlq inspect`, `dlq replay FAILURE_ID corrected.json` |
| Replay Bronze or Kafka retention | `replay data/bronze --to-kafka --limit 20 --run-id historical`, `replay --to-kafka --kafka-from raw --limit 20` |
| Process isolated replay | `stream start --once --replay --no-windows` |
| Reconcile a bounded run | `reconcile practice --expected 100` |
| Measure live streaming | `benchmark streaming --sizes 1000 10000 --rates 0 --wait 180` |

For notebook and CLI execution outside the container, launch from the repository root. Spark resolves pinned Maven connectors or accepts a comma-separated `LIVELENS_SPARK_JARS` list. The verified PySpark build includes Hadoop client 3.5.0 and Scala 2.13. Direct boto3 publication handles MinIO, so no Hadoop AWS connector is needed here. The pinned PostgreSQL JDBC driver supports reads if required.

## Event time and recovery

Publication is the event-time basis when available. Missing publication uses ingestion. Invalid timestamps and future values beyond the broker timestamp plus five minutes go to DLQ. Spark normalizes text with native expressions and validates the full canonical JSON at the bounded callback boundary. The original event and content hash are preserved in the validated payload. Python UDFs would impose per-row serialization and obscure Catalyst optimization.

Window queries consume the validated topic with independent checkpoints, using one-minute tumbling, five-minute tumbling, and five-minute windows sliding each minute. Counts use distinct IDs within a window for each source and each matched topic. A window updated by two arrivals is upserted by its natural key. A late event can reach Silver and PostgreSQL after the window watermark causes Spark to drop its window update. Consult per-query progress and the latest nonzero watermark-drop snapshot for dropped state rows. Window state retains unique IDs and requires workload testing before larger deployments.

Use the same namespace, root and checkpoint identity to resume a failed stream. Keep checkpoint roots and warehouse ownership together. An incompatible schema or stateful query change calls for a new namespace or fresh explicitly chosen checkpoint and a planned rebuild. Never delete live checkpoints to fix offset lag. A Kafka outage leaves a pending outbox batch. Retry with the same sink, bootstrap setting, namespace and Bronze state path. Already-archived Phase 1 events should be sent with explicit historical replay.

Silver files use `stream=<namespace>/date=<UTC event-day>/source=<source>/batch-<batch-key>.parquet`. A retry uses the same file keys. PostgreSQL is committed first and a batch is marked complete only after the external sinks succeed. A crash across sinks can expose a partial view or duplicate Kafka emissions. A complete batch can resume without rewriting facts. Reconcile named runs before downstream consumption where completeness matters.

Corrections are limited to a new, valid Event v1.0 with preserved event identity where known. The isolated replay topic is the default. Stored live record contents are omitted from DLQ samples. Broker-only malformed bytes may be unattributed if they have no valid run label.

[Streaming architecture](../architecture/streaming-architecture.md) · [Warehouse schema](../architecture/database-schema.md) · [Completion and verification](../../reports/phase2/COMPLETION_REPORT.md)
