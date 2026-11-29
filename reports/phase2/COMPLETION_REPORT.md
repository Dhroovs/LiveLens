# LiveLens Phase 2 completion report

Phase 2 extends the existing LiveLens repository with acknowledged Kafka delivery, Spark Structured Streaming, Silver Parquet, PostgreSQL analytics, DLQ, replay, lineage and reconciliation. Windows verification used Docker-free Ubuntu 24.04 under WSL. The Docker Compose profiles are implemented and their configuration was inspected. Docker execution and MinIO remain open.

## Phase 1 audit

The starting Git tree was clean. The audit covered the connectors, configuration, Event v1.0, the archive sink and SQLite state, Compose, CI, handbook and benchmark. The original suite reported 25 passed and one skipped. A 30-slot run accepted 21, quarantined 9 and rejected 3 extra duplicate emissions. Replay classified all 21 as duplicates.

Phase 1's archive interface writes bytes, while Kafka needs event acknowledgements. A separate batch publisher now runs inside the existing SQLite outbox completion boundary. It preserves the local mode and storage formats. A pre-existing Bronze event can be explicitly replayed to Kafka. Archive and Kafka publication are not a distributed transaction.

## Verified behavior

| Check | Result |
| --- | --- |
| Kafka and warehouse startup | Started Apache Kafka 4.0.0 in KRaft mode and PostgreSQL 16.15 natively in WSL. The five demo topics each had three partitions and one replica. |
| Phase 2 synthetic demo | 100 acknowledged Kafka messages produced 70 validated events and 30 DLQ records. The upstream simulator also detected 10 duplicate emissions before Kafka. |
| Silver and PostgreSQL | All 70 accepted demo IDs matched across warehouse and Silver. No pending batches or unaccounted receipts. |
| Physical duplicate and lineage | A second Kafka offset for the same ID was classified as duplicate. The lineage query showed both records and the original Silver batch. |
| Event time and windows | One-minute, five-minute and sliding results were written. A late valid event remained in the core outputs. Spark reported dropped expanded window rows when it was outside the watermark. |
| Restart and historical replay | Restarted the original core checkpoint. Isolated replay of 20 Bronze records produced 20 duplicate outcomes and no additional facts. |
| Kafka outage | A dedicated broker was unavailable during initial publish. One durable batch held 25 IDs. After broker startup, 25 messages were acknowledged and the pending count fell to zero. |
| PostgreSQL outage | A Spark callback failed with PostgreSQL unavailable. After starting the isolated database and applying migrations, the original checkpoint processed and reconciled all 25 events. |
| Corrected DLQ replay | A rejected synthetic event was corrected and accepted via replay. A second attempt for the same failure was refused. |
| Offline Spark | File input into SQLite and Silver produced 20 accepted records, one duplicate and one rejected. A second process reused the checkpoint and reconciled the 22 original arrivals. |
| SQL and analysis | All 27 analytics statements executed against the populated PostgreSQL warehouse. The index experiment used 162,076 facts. The Phase 2 notebook ran with actual Silver, SQL and benchmark data. |
| Live Hacker News and RSS | 90 fetched and 48 filtered by the source configuration. Kafka, PostgreSQL and Silver reconciled all 42 accepted events, including two from Hacker News and 40 from RSS. |
| Tests | Windows offline suite reported 32 passed and 4 opt-in cases skipped. The WSL suite reported 35 passed, 0 failed and 1 skipped for MinIO. |
| Reddit | Live access still requires approved credentials. |
| Docker and MinIO | Docker was unavailable on the host and in WSL. The standalone MinIO archive returned HTTP 410. Compose startup, the UI containers and MinIO storage remain unverified. |

Observed evidence is available in [demo reconciliation](demo-reconciliation.json), [live reconciliation](live-source-reconciliation.json) and [outbox recovery](outbox-recovery.json), [PostgreSQL recovery](postgres-recovery.json), [watermark evidence](late-event-watermark.json) and [corrected DLQ replay](corrected-dlq-replay.json).

## Environment and design

The host is Windows, with 22 logical CPUs. WSL reported 7.5 GiB RAM and approximately 83 GiB free on the workspace drive during the audit. The native stack ran Python 3.13.12, OpenJDK 21.0.13.1, PySpark 4.3.0, Kafka 4.0.0, PostgreSQL 16.15, Confluent Kafka 2.13.2, SQLAlchemy 2.0.48, Alembic 1.18.4, psycopg 3.3.3 and PyArrow 26.0.1. The Windows offline environment used Python 3.13.14. Spark uses Scala 2.13 and Hadoop client 3.5.0. The Spark Kafka connector matches version 4.3.0 and JDBC is pinned to 42.7.9. The optional MinIO sink uses boto3 directly.

Windows Application Control blocked the native Confluent DLL. Linux Python under WSL ran the same pinned dependencies. Spark reported a pandas 3 compatibility warning. The pipeline uses Spark DataFrames, PyArrow and SQLAlchemy without the pandas API on Spark. A wheel built on Windows lacked Linux Spark script execute bits, so the isolated verification wheel scripts were made executable within the WSL virtual environment.

The warehouse claims one transaction per checkpoint identity and batch ID. Broker offsets are recorded individually. Deterministic Silver keys and unique database facts make retries safe within each sink. Raw Kafka can be redelivered across publisher restarts, and a partial external publication can briefly expose different stages. The development broker has one replica and plaintext loopback listeners. The Compose PostgreSQL initialization role owns the local database. A production deployment needs separate application and migration roles, service authentication, TLS and managed secrets. The source adapters retain Phase 1's privacy policy and live artifacts remain ignored.

## Files and commands

Phase 2 adds `src/livelens/streaming/`, `configs/streaming.yaml`, `requirements-phase2.txt`, `migrations/`, `sql/`, `infrastructure/`, streaming and recovery scripts, tests, analysis and architecture documentation. Phase 1 code changes are limited to CLI wiring, the optional publisher boundary and infrastructure configuration.

Key executed commands in the Windows or WSL project environment included:

```text
python -m pytest -q
python -m ruff check .
python -m ruff format --check .
python -m livelens.cli doctor --phase2
python -m livelens.cli kafka init
python -m livelens.cli database migrate
python scripts/phase2_demo.py --running-services --output reports/phase2/demo-reconciliation.json
python scripts/phase2-offline.py
python -m livelens.cli database sql --limit 3
```

To repeat on Docker Desktop, set the local PostgreSQL password in `.env`, install `requirements-phase2.txt` and run `python scripts/phase2_demo.py`. The complete run, shutdown and checkpoint instructions are in the [Phase 2 guide](../../docs/phases/phase-2.md). Stop only the project services with `docker compose --profile streaming stop spark kafka postgres`. Preserve checkpoints and volumes between ordinary restarts.

## Measured results

The unrestricted 100,000-event run completed in 149.28 seconds at 669.9 events/s and reconciled every ID. The 100-events/s offered workload completed at 70.7 events/s after draining the final batches and measured 3.27 seconds P95 from broker timestamp to Spark processing start. Window queries were disabled during the throughput runs. The largest burst measured 126.26 seconds P95 as Kafka accumulated backlog. See [benchmark results](BENCHMARK.md), [warehouse query plans](query-plan.json) and the [Silver analysis chart](silver-analysis.png).

## Phase 3 readiness and interview revision

The validated topic carries the original Event v1.0 plus normalized text, topics, Kafka coordinates and processing metadata. Phase 3 can add versioned inference in a new consumer group. Keep the warehouse fact grain and canonical event ID stable. The [study guide](../../docs/learning/phase-2-study-guide.md), [SQL exercises](../../docs/learning/phase-2-sql-practice.md) and [Phase 3 handoff](../../docs/phases/phase-3-handoff.md) cover stable keys, checkpoint-managed offsets, watermarks, at-least-once delivery and inference integration.

Prospective résumé bullets grounded in verification follow.

- Built a Kafka and PySpark Structured Streaming pipeline with PostgreSQL warehouse facts and partitioned Silver Parquet.
- Implemented durable SQLite outbox recovery and verified broker acknowledgements cleared staged work after an outage.
- Verified event-time tumbling and sliding windows, watermark handling, DLQ routing and duplicate-safe replay.
- Designed transactional warehouse persistence, 27 analytical SQL queries and run-level cross-sink reconciliation.
