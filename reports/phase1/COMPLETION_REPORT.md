# LiveLens Phase 1 completion report

Phase 1 is implemented in the local workspace. The offline pipeline, local storage, live Hacker News and live RSS were verified on Windows. Reddit and MinIO have separate external prerequisites.

## Verification

| Check | Observed result |
| --- | --- |
| Environment | Python 3.13.14 in `.venv`, Git 2.56.0.windows.4, valid configuration and working local storage |
| Offline simulation | 1,000 normal fixtures accepted and written to JSONL and Parquet |
| Restart deduplication | A new CLI process classified all 1,000 repeated fixtures as duplicates |
| Malformed inputs | 40 generated slots produced 28 accepted records, 12 quarantined records and 4 duplicate arrivals |
| Replay | 1,028 duplicates against the existing ledger and 1,028 accepted events into a fresh ledger |
| Storage consistency | 1,028 matching unique event IDs in JSONL and Parquet |
| Hacker News | First live poll fetched 50 records, accepted 7 and filtered 43. A restart reused the recent-ID checkpoint. |
| RSS | The two default feeds supplied 40 accepted records. A later poll recognized 40 duplicates. |
| Reddit | Missing credentials and PRAW listing behavior exercised offline. Live access requires approved credentials. |
| MinIO | Docker and Compose were unavailable. The opt-in MinIO test was skipped. |
| Quality | Ruff lint and format checks passed. Pytest reported 25 passed, 0 failed and 1 skipped. |
| Analysis | [Summary](analysis.json), [chart](ingestion-analysis.png) and [analysis notebook](../../notebooks/phase-1-ingestion-analysis.ipynb). All notebook code cells executed. |

## Scope and design

The project includes YAML configuration, four connector implementations, Event v1.0 and its JSON Schema, polling and replay, quarantine, structured logs, metrics, a local sink and S3-compatible sink, source checkpoints and a durable SQLite outbox. It also includes a reproducible dependency lock, offline CI workflow, PowerShell-compatible setup, an analysis notebook, an executable demo, and documentation for upcoming phases.

The main paths are `src/livelens/`, `configs/`, `tests/`, `scripts/`, `notebooks/`, `docs/`, `reports/phase1/`, `data/samples/`, `docker-compose.yml` and `.github/workflows/phase1.yml`. Core dependencies include Python, Pydantic, requests, Feedparser, PRAW, SQLite, PyArrow and boto3.

SQLite couples an event ID reservation with the pending payload. Partial publication was tested by failing the Parquet write after creating JSONL. A restart finished the batch using the same keys. A successful batch can still be observed one file at a time. Raw snapshots, validated Bronze and quarantine preserve different levels of source detail. The application does not store author fields or fetch full RSS articles. Credentials are read from environment variables, local services are bound to localhost, and generated live datasets are ignored by Git. No cloud services were provisioned. [Storage ADR](../../docs/decisions/0001-bronze-and-outbox.md) · [Retention strategy](../../docs/architecture/data-contract.md)

## Commands

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-lock.txt
.\.venv\Scripts\python.exe -m pip install --no-deps -e .
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m livelens.cli doctor
.\.venv\Scripts\python.exe scripts/demo.py --output reports/phase1
.\.venv\Scripts\python.exe -m livelens.cli ingest --source hackernews --once
.\.venv\Scripts\python.exe -m livelens.cli ingest --source rss --once
.\.venv\Scripts\python.exe -m livelens.cli schema docs/architecture/event.schema.json
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m ruff format --check .
.\.venv\Scripts\python.exe -m pytest -q --basetemp data/pytest-local
.\.venv\Scripts\python.exe -m livelens.cli benchmark
.\.venv\Scripts\python.exe -m livelens.cli benchmark --sizes 1000 --memory --output reports/phase1/memory-benchmark.json
```

The initial dependency set was installed into the isolated environment and frozen into the committed lock. The two live checks used separate ignored data directories. In this environment, Windows restricted the default Pytest temporary path, so the final verification used a dedicated directory under `data/`. PowerShell also blocked direct script execution, so the demo uses Python and leaves execution policy untouched. Python 3.13 was the available runtime. RSS now uses the publisher's current Python Insider feed URL and keeps valid entries by default while still annotating topic matches.

## Benchmark and Phase 2 readiness

See the [benchmark report](BENCHMARK.md) for measured timings, throughput, rejection counts, latency and storage size. The largest run processed 110,000 arrivals in 45.58 seconds at 2,413.2 arrivals/s, with 116.79 ms P95 to batch completion. Measurements cover the local synthetic pipeline and exclude live API calls. A transient Windows file lock interrupted one benchmark's cleanup. Benchmark directories now use best-effort cleanup and stay outside Git.

Before moving forward, practice explaining the exchange between the SQLite transaction and the file writes. Then walk a fixture through schema validation, topic matching, deduplication and replay, and explain why both JSONL and Parquet are retained. Use the [study guide](../../docs/learning/phase-1-study-guide.md) and [interview questions](../../docs/learning/phase-1-interview-preparation.md) for revision.

The locally verified event contract and replay workflow are ready to start Kafka and PySpark integration. The [Phase 2 handoff](../../docs/phases/phase-2-handoff.md) describes event keys, broker acknowledgements, checkpointing and downstream reconciliation. Live Reddit access and MinIO verification remain open environment checks.
