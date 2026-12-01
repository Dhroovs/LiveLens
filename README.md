# LiveLens

**Real-Time AI-Powered Social Intelligence & Data Streaming Platform**

See beyond the data.

LiveLens addresses a practical data engineering problem. Public signals arrive across different services and formats, and delayed or invalid records can mislead downstream analytics. Phase 1 retrieves, validates and durably lands those signals so the later streaming and AI layers have a stable contract.

## Open the workspace

LiveLens combines a local data pipeline with an interactive dashboard. The browser opens a synthetic workspace with 97 events across five topics. Explore the event feed, view sentiment and topic trends, search the evidence index, or ask Lens AI and inspect its citations.

![LiveLens intelligence overview](reports/phase5/overview.png)

Build the frontend in `web/` with `npm ci` and `npm run build`, then run `python scripts/phase5_serve.py` from the root of the pinned Python environment. Open **http://127.0.0.1:8085/**. The [Phase 5 guide](docs/phases/phase-5.md) includes PowerShell and Bash commands, browser tests, and the public replay build.

| Resource | What it covers |
| --- | --- |
| [Phase 5 completion report](reports/phase5/COMPLETION_REPORT.md) | Verified results, screenshots and remaining limits |
| [Master study guide](docs/learning/LIVELENS_MASTER_STUDY_GUIDE.md) | Python, SQL, Kafka, PostgreSQL, NLP, RAG and FastAPI |
| [Interview kit](docs/learning/PHASE_5_INTERVIEW_KIT.md) | Questions, explanation scripts and a seven-day practice plan |
| [Portfolio presentation](docs/portfolio/LIVELENS_PRESENTATION.md) | Slide-ready outline and speaker notes |

## Phase 1 architecture

```mermaid
flowchart LR
    A[Hacker News, RSS, Reddit and simulator] --> B[Ingestion engine]
    B --> C[Event v1.0 validation]
    C -->|Rejected| F[SQLite deduplication and batch outbox]
    C -->|Valid| E[Topic matching and source snapshots]
    E --> F[SQLite deduplication and batch outbox]
    F --> G[Bronze JSONL and Parquet]
    F --> H[Minimized raw JSONL]
    F --> D[Quarantine JSONL]
    G --> I[Inspection, replay and analysis]
    G --> J[Local files or MinIO]
```

Each destination keeps its own SQLite ledger. Quarantine, raw and Bronze artifacts share the configured backend. Local files are the default. A topic-filtered record can still have a minimized raw snapshot.

| Phase | Scope |
| --- | --- |
| 1 | Data ingestion and engineering foundation |
| 2 | Kafka, PySpark streaming, Silver Parquet and PostgreSQL |
| 3 | AI, ML, NLP and MLOps |
| 4 | Orchestration, data quality, observability and generative AI |
| 5 | Dashboard, cloud deployment, testing and professional documentation |

Python, Pydantic, requests, Feedparser, PRAW, SQLite, PyArrow and boto3 power Phase 1. Docker Compose describes the optional MinIO infrastructure, and Pytest and Ruff cover offline quality checks. Phase 2 adds the streaming stack below. Phase 3 adds the intelligence layer below. Phase 4 adds evidence-backed intelligence and operational workflows. Phase 5 provides the web workspace and a static recruiter replay.

## Phase 4 intelligence and operations

Phase 4 adds versioned evidence snapshots, hybrid retrieval, a loopback Copilot, Gold analytics, quality validation and local orchestration and observability. Run the synthetic demo from the [Phase 4 guide](docs/phases/phase-4.md), review the [verification report](reports/phase4/COMPLETION_REPORT.md) and use the [Phase 5 backend handoff](docs/phases/phase-5-handoff.md) for API integration.

## Phase 3 intelligence

```mermaid
flowchart LR
    V[Validated Kafka or Silver archive] --> I[Independent AI inference]
    T[Labelled TweetEval and pinned model artifacts] --> I
    I --> P[Versioned predictions and enriched Parquet]
    I --> S[PostgreSQL and pgvector]
    I --> R[Review and monitoring]
    T --> M[MLflow experiments]
```

Phase 3 adds independent Kafka enrichment, English sentiment and emotion models, domain aspects, entity extraction, MiniLM embeddings, exact vector search, statistical analytics and a loopback FastAPI lab. It preserves the Phase 2 event schema.

On the same 600 held-out English TweetEval examples, RoBERTa achieved **0.707 macro F1**, logistic regression **0.561**, VADER **0.517**, and Naive Bayes **0.435**. The small BERT-tiny fine-tune achieved **0.265** and remains a research experiment. Read the model cards before interpreting these results outside the benchmark.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-phase3.txt
.\.venv\Scripts\python.exe -m livelens.cli ai doctor
.\.venv\Scripts\python.exe scripts/phase3_demo.py --profile lightweight
```

Use the [Phase 3 guide](docs/phases/phase-3.md) for model downloads, WSL streaming, MLflow and API startup. See the [completion report](reports/phase3/COMPLETION_REPORT.md), [benchmark report](reports/phase3/BENCHMARK.md), [model cards](ml/model_cards/README.md) and [Phase 4 handoff](docs/phases/phase-4-handoff.md).

## Phase 2 streaming stack

The optional Kafka sink reuses Phase 1's archive and SQLite outbox. Kafka carries raw events to Spark, which writes Silver Parquet and PostgreSQL, sends invalid records to a DLQ, and maintains event-time windows with independent checkpoints.

```mermaid
flowchart LR
    A[Phase 1 ingestion] --> B[SQLite outbox]
    B --> C[Bronze archive]
    B --> D[Kafka raw and replay]
    D --> E[Spark core]
    E --> F[Silver Parquet and PostgreSQL]
    E --> G[DLQ and metrics]
    E --> H[Validated Kafka]
    H --> I[Event time windows]
```

| Topic suffix | Role |
| --- | --- |
| `events.raw.v1` | Kafka input from ingestion |
| `events.validated.v1` | Standardized output for analytics and future AI |
| `events.dlq.v1` | Invalid records and their Kafka coordinates |
| `metrics.pipeline.v1` | Observed processing metrics |
| `events.replay.v1` | Explicitly isolated historical and corrected input |

Install `requirements-phase2.txt`, set `POSTGRES_PASSWORD` in `.env`, and run the demo from the repository root.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-phase2.txt
.\.venv\Scripts\python.exe scripts/phase2_demo.py
```

Phase 2 was verified natively in WSL. The largest run completed 100,000 synthetic events in 149.28 seconds, with all IDs reconciled. The paced 100-events/s case measured 3.27 seconds P95 from the broker timestamp to processing start. The integration suite reported 35 passed and one skipped. Docker profiles and MinIO remain unverified.

See [Phase 2 benchmark](reports/phase2/BENCHMARK.md), [Phase 2 operations](docs/phases/phase-2.md), [streaming architecture](docs/architecture/streaming-architecture.md), [PostgreSQL schema](docs/architecture/database-schema.md), [verification and benchmarks](reports/phase2/COMPLETION_REPORT.md) and [Phase 3 handoff](docs/phases/phase-3-handoff.md).

## Install and run on Windows

From the repository root, use Python 3.13. The lock was resolved and verified with Python 3.13.14.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-lock.txt
.\.venv\Scripts\python.exe -m pip install --no-deps -e .
.\.venv\Scripts\python.exe scripts/demo.py
```

The demo creates an isolated, ignored folder under `data/`. It uses separate processes to verify restart deduplication, quarantine, replay into both the original and a fresh ledger, and JSONL/Parquet consistency. It generates an analysis PNG and JSON under the demo directory. On Linux and macOS, use `.venv/bin/python` in the same commands.

Run the CLI with `.\.venv\Scripts\livelens.exe` in PowerShell or `.venv/bin/livelens` on Linux and macOS. The examples below use the shorter `livelens` name for an activated environment.

```text
livelens --help
livelens doctor
livelens sources
livelens ingest --source hackernews --once
livelens ingest --source rss --once
livelens ingest --source all --continuous
livelens simulate --count 1000 --seed 42
livelens simulate --scenario malformed --count 40
livelens simulate --scenario burst --rate 100
livelens simulate --scenario recovery --count 40
livelens replay
livelens replay path/to/bronze
livelens inspect --limit 3
livelens quarantine
livelens stats
livelens benchmark
livelens schema docs/architecture/event.schema.json
```

Replay reads Bronze JSONL and preserves the stored event contract and timestamps. To restore data into an empty ledger, use a different `LIVELENS_DATA_DIR` and pass the original Bronze directory. Ctrl+C stops continuous ingestion and interrupts retry waits. In-flight requests may need to finish or time out.

## Configure sources and storage

Copy `.env.example` to `.env` if you need deployment settings or credentials. Precedence for general settings is process environment, then `.env`, then `configs/settings.yaml`, then model defaults. `LIVELENS_CONFIG_DIR` selects a different config folder. `configs/topics.yaml` defines English topic labels and keyword phrases. `configs/sources.yaml` defines source limits, polling intervals, allowlisted feeds, subreddits and topic filtering. Use a fresh data directory to reprocess the same Hacker News window after changing topic filters.

| Setting | Default |
| --- | --- |
| Storage and data directory | Local, `data` |
| Batch size and source workers | 250 records, 4 workers |
| Request timeout and total attempts | 8 seconds, 3 |
| Hacker News | 60-second interval, 50 IDs, topic filter on |
| RSS | 300-second interval, 30 entries per feed, topic filter off |
| Reddit | 120-second interval, 30 posts, topic filter on and approved credentials required |

- Hacker News incrementally checks recent public story IDs. [Official Hacker News API](https://github.com/HackerNews/API)
- RSS reads the NASA news and Python Insider public feeds. The adapter limits excerpts to 2,000 characters and leaves article pages alone. [NASA RSS feeds](https://www.nasa.gov/rss-feeds/) · [Python Insider feed announcement](https://blog.python.org/2026/03/the-python-insider-blog-has-moved/)
- Reddit polls approved public listings via PRAW. Apply through the Data API access process, review the conditions on your approved use, and enter the issued client ID, secret and a descriptive user agent in `.env`. Missing credentials leave Reddit unavailable while other sources continue. [Reddit Data API access](https://support.reddithelp.com/hc/en-us/articles/14945211791892-Developer-Platform-Accessing-Reddit-Data)
- The simulator uses deterministic fixture IDs and text. Its sentiment labels are inputs for testing. A burst temporarily increases its rate and shifts the fixture sentiment, while recovery inserts delays, out-of-order times and outage markers.

JSONL stores one readable JSON object per line. Parquet stores typed columns in compressed batches for analytics. Both use `bronze/source=<source>/date=<UTC-date>/hour=<UTC-hour>/`. MinIO uses the same prefixes as object keys. Rejected input goes to `quarantine/` and valid live-source snapshots go to `raw/`. See the [contract and retention notes](docs/architecture/data-contract.md) before retaining live data.

### Optional MinIO

Set `MINIO_ROOT_USER` and `MINIO_ROOT_PASSWORD` in `.env`, then run the following from PowerShell.

```powershell
docker compose up -d --wait
docker compose ps
docker compose logs minio
$env:LIVELENS_STORAGE = "minio"
.\.venv\Scripts\livelens.exe doctor
.\.venv\Scripts\livelens.exe simulate --count 100
.\.venv\Scripts\livelens.exe inspect
docker compose down
Remove-Item Env:LIVELENS_STORAGE
```

The browser console is at `http://127.0.0.1:9001`. The first CLI health check creates the configured bucket when absent. Compose shutdown preserves the named volume. Docker was unavailable on the verification machine. Run the optional test with MinIO available and `LIVELENS_TEST_MINIO=1` set, then select `pytest -m minio`.

## Tests, analysis and benchmark

```powershell
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m ruff format --check .
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m livelens.cli benchmark
```

Open [the analysis notebook](notebooks/phase-1-ingestion-analysis.ipynb) in VS Code and select the project virtual environment. The [analysis chart](reports/phase1/ingestion-analysis.png) compares topic distribution, volume, storage and quality for the offline demo. See [benchmark results](reports/phase1/BENCHMARK.md) for measured throughput, latency and configuration. The 100,000-slot run processed 110,000 arrivals in 45.58 seconds, or 2,413 arrivals per second. The [completion report](reports/phase1/COMPLETION_REPORT.md) records verification and environmental limitations.

## Repository map

| Path | Contents |
| --- | --- |
| `src/livelens/` | Configuration, contract, connectors, engine, state, storage and CLI |
| `configs/` | Deployment defaults, source settings and topics |
| `data/samples/` | Valid and invalid event examples |
| `tests/` | Offline pipeline checks and opt-in MinIO integration test |
| `scripts/`, `notebooks/` | Offline demo, analysis export and exploratory notebook |
| `docs/`, `reports/phase1/` | Architecture, learning material, decisions and measured results |
| `.github/workflows/`, `docker-compose.yml` | Offline CI and local object-store configuration |

## Troubleshooting and limits

- If PowerShell blocks activation scripts, use the virtual environment executable paths above.
- If the system pytest temp directory is inaccessible, run tests with `--basetemp data/pytest-local`. Pytest replaces the directory passed to that option, so use a dedicated test directory.
- If a source returns zero Bronze rows, check the source enable flag, logs, configured keywords and checkpoint. A successful live poll can return no matches.
- If publication is interrupted, restore access to the original target and resume ingestion or replay. The pending batch has stable artifact keys. Multiple files can become visible at different times.
- If a repeated run writes no files, inspect `duplicates` and `stats`. Reuse the same data directory to test restart behavior or a new directory to accept the fixtures again.
- Live listings are bounded, SQLite serializes publication, and source updates and removals require separate handling. This foundation has no cross-system exactly-once guarantee.

Read the [Phase 1 walkthrough](docs/phases/phase-1.md), [study guide](docs/learning/phase-1-study-guide.md), [interview preparation](docs/learning/phase-1-interview-preparation.md) and [Phase 2 handoff](docs/phases/phase-2-handoff.md) to follow the implementation from ingestion through publication.
