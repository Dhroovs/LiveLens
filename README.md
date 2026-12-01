<p align="center">
  <img src="web/public/lens.svg" width="88" height="88" alt="LiveLens eye logo">
</p>

<h1 align="center">LiveLens</h1>

<p align="center"><strong>Social signal intelligence, from ingestion to evidence-backed answers.</strong></p>

<p align="center">
  <a href="https://dhroovs.github.io/LiveLens/">Recruiter demo</a> ·
  <a href="#product-gallery">Product gallery</a> ·
  <a href="#run-locally">Run locally</a> ·
  <a href="#how-it-works">Architecture</a> ·
  <a href="#engineering-results">Measured results</a>
</p>

<p align="center">
  <img alt="Python 3.13" src="https://img.shields.io/badge/Python-3.13-3776AB">
  <img alt="React and TypeScript" src="https://img.shields.io/badge/React-TypeScript-2563EB">
  <img alt="FastAPI" src="https://img.shields.io/badge/API-FastAPI-009688">
  <img alt="Local and static demo editions" src="https://img.shields.io/badge/Editions-Local%20%2B%20Static-EA51AA">
</p>

![LiveLens landing page with the eye logo and demo entry point](reports/phase5/landing.png)

LiveLens collects approved public signals or deterministic synthetic events, preserves a replayable archive, and turns the records into searchable evidence and analytical views. The web workspace lets a reviewer inspect volume, sentiment and topics, then follow an AI answer back to a cited record.

| Edition | What you can try |
| --- | --- |
| [GitHub Pages recruiter demo](https://dhroovs.github.io/LiveLens/) | Explore 97 synthetic events across five topics, compare topics, switch themes, search replay titles and view a recorded CPU-generated answer |
| Local engineering workspace | Query FastAPI, run lexical or hybrid search, generate interval reports, inspect quality and use extractive or optional local CPU Copilot responses |
| Local engineering stack | Exercise ingestion, Kafka, Spark, PostgreSQL, model evaluation, Airflow, dbt, Prometheus and Grafana with the phase guides |

GitHub Pages serves a static replay. Kafka, Spark, PostgreSQL, Airflow, inference and observability run as separate local services.

## Product gallery

The screenshots come from browser tests against the working application. Select an image to view it at full resolution.

### Monitor signals and sentiment

| Intelligence overview | Event replay on mobile |
| --- | --- |
| [![Overview charts, radar of topic counts, recent events and sentiment](reports/phase5/overview.png)](reports/phase5/overview.png) | [![Responsive overview and navigation on a phone-width viewport](reports/phase5/mobile.png)](reports/phase5/mobile.png) |
| Daily volume, ranked topics, recent records and VADER sentiment mix | The workspace at a 390 px viewport |

### Explore topics and search evidence

| Topic comparison | Hybrid search |
| --- | --- |
| [![Clean energy topic details and comparison](reports/phase5/topics.png)](reports/phase5/topics.png) | [![Evidence results for a solar megawatts query](reports/phase5/search.png)](reports/phase5/search.png) |
| Drill down to records and compare event volumes | Search the snapshot and inspect retrieved excerpts |

### Ask Lens AI and generate reports

| Cited Copilot response | Interval report |
| --- | --- |
| [![Dark-mode Copilot answer with evidence citations](reports/phase5/copilot.png)](reports/phase5/copilot.png) | [![Generated UTC interval report and JSON link](reports/phase5/report.png)](reports/phase5/report.png) |
| Extractive response with event-linked citations | Reproducible JSON report tied to the snapshot |

[![Local SmolLM2 CPU Copilot response citing the 40-megawatt result](reports/phase5/cpu-answer.png)](reports/phase5/cpu-answer.png)

The CPU browser test verified the expected **40-megawatt** answer and a supporting citation on the small Phase 4 fixture.

### Inspect data and operations

| Pipeline health | Source coverage |
| --- | --- |
| [![Bronze, Silver, evidence and workspace stages with API health](reports/phase5/pipeline.png)](reports/phase5/pipeline.png) | [![Observed simulator source and its event count](reports/phase5/sources.png)](reports/phase5/sources.png) |
| Processing stages and the current API health probe | Sources represented in the selected snapshot |

| Model evaluation | Snapshot quality |
| --- | --- |
| [![Model lab with held-out sentiment macro F1 by model](reports/phase5/model-lab.png)](reports/phase5/model-lab.png) | [![Quality checks for timestamps, classifications and chunk counts](reports/phase5/quality.png)](reports/phase5/quality.png) |
| Recorded TweetEval results, separate from dashboard sentiment | Event, chunk and timestamp validation summaries |

## How it works

```mermaid
flowchart LR
    A[Approved sources and simulator] --> B[Python validation and SQLite outbox]
    B --> C[Bronze JSONL and Parquet]
    B --> D[Kafka raw events]
    D --> E[Spark validation and windows]
    E --> F[Silver Parquet and PostgreSQL]
    E --> G[Independent NLP worker]
    G --> H[Versioned predictions and vectors]
    F --> I[dbt Gold views]
    H --> I
    C --> J[Versioned evidence index]
    J --> K[Hybrid retrieval and cited Copilot]
    K --> L[FastAPI]
    I --> L
    L --> M[React workspace]
    L --> N[Prometheus and Grafana]
    O[Airflow] --> J
    O --> I
```

| Phase | What it adds | Walkthrough |
| --- | --- | --- |
| 1 · Ingestion | Hacker News and RSS adapters, approved Reddit support, validation, quarantine, durable Bronze archive and replay | [Ingestion guide](docs/phases/phase-1.md) |
| 2 · Streaming | Kafka acknowledgement boundary, Spark micro-batches, event-time windows, Silver storage and PostgreSQL receipts | [Streaming guide](docs/phases/phase-2.md) |
| 3 · AI and MLOps | Sentiment, emotion, aspect and entity inference, MiniLM embeddings, pgvector and MLflow evaluation | [Intelligence guide](docs/phases/phase-3.md) |
| 4 · RAG and operations | Evidence snapshots, hybrid retrieval, citation validation, read-only analytics, Airflow, dbt and monitoring | [Operations guide](docs/phases/phase-4.md) |
| 5 · Product | React and TypeScript workspace, replay site, browser tests and portfolio documentation | [Workspace guide](docs/phases/phase-5.md) |

The SQLite outbox keeps pending publication work recoverable. Kafka acknowledges publication independently of the Bronze write. Spark records Silver processing receipts, and the AI consumer uses stable prediction identities so replay can be measured. Evidence snapshots and interval reports are content-addressed. The Copilot validates citation IDs against its retrieved evidence, and the local SQL explorer backend compiles known intents into parameterized read-only queries.

## Run locally

Install **Python 3.13** and **Node 22**, then clone this repository. The workspace starts with synthetic data and requires no source credentials.

**PowerShell**

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-phase4.txt
.\.venv\Scripts\python.exe -m pip install --no-deps -e .
Push-Location web
npm.cmd ci
npm.cmd run build
Pop-Location
.\.venv\Scripts\python.exe scripts/phase5_serve.py
```

**Bash**

```bash
python3.13 -m venv .venv
.venv/bin/python -m pip install -r requirements-phase4.txt
.venv/bin/python -m pip install --no-deps -e .
(cd web && npm ci && npm run build)
.venv/bin/python scripts/phase5_serve.py
```

Open **http://127.0.0.1:8085/**. With the same server running, FastAPI publishes its schema and interactive documentation at **http://127.0.0.1:8085/docs**. Use the [Phase 5 walkthrough](docs/phases/phase-5.md) to load another evidence snapshot or build the public replay. Use the earlier guides to bring up individual infrastructure components.

### Five-minute walkthrough

1. Select **Explore the demo** and inspect volume, sentiment and trending topics.
2. Open **Clean energy**, inspect its records and compare it with another topic.
3. Search for **solar megawatts**, then ask **How many megawatts did the solar facility reach?** in Lens AI.
4. Check the evidence cards and generate the January 1–8, 2026 report in the local workspace.
5. Open Pipeline, Data quality and Model lab to see the readiness probe, validation counts and held-out evaluation.

## Engineering results

| Measurement | Verified result | Details |
| --- | --- | --- |
| Ingestion load | 110,000 arrivals in 45.58 seconds | [Phase 1 benchmark](reports/phase1/BENCHMARK.md) |
| Streaming reconciliation | 100,000 synthetic event IDs reconciled in the largest Phase 2 run | [Phase 2 benchmark](reports/phase2/BENCHMARK.md) |
| English sentiment | RoBERTa 0.707 macro F1 and logistic regression 0.561 on 600 held-out TweetEval examples | [Phase 3 evaluation](reports/phase3/sentiment.json) |
| Replay audit | 12 Kafka/Spark events produced 108 predictions, with zero new predictions on a second pass | [Streaming audit](reports/phase4/upstream-stream-audit.json) |
| Warehouse and monitoring | Three Gold views, 10 passing dbt tests, a successful Airflow retry and a firing Prometheus outage alert | [Phase 4 report](reports/phase4/COMPLETION_REPORT.md) |
| Local CPU Copilot | Four structurally valid citations and two correct answers on four benchmark questions | [Model benchmark](reports/phase4/local-model.json) |
| Product regression | 47 pytest passes, five opt-in skips, and four Chromium checks across engineering, mobile, CPU inference and public replay | [Phase 5 report](reports/phase5/COMPLETION_REPORT.md) |

The benchmark reports record their inputs and environment. Treat the tiny Copilot fixture as an integration and relevance check. A valid citation identifies the retrieved record and still requires checking whether that record supports the answer.

## Repository guide

| Path | Contents |
| --- | --- |
| [`src/livelens/`](src/livelens/) | Ingestion, streaming, model and evidence services |
| [`web/`](web/) | React UI, eye branding, static replay and Chromium tests |
| [`warehouse/`](warehouse/) | dbt Gold models and data tests |
| [`orchestration/`](orchestration/) and [`observability/`](observability/) | Airflow workflows, Prometheus rules and Grafana provisioning |
| [`scripts/`](scripts/) and [`tests/`](tests/) | Reproducible demos, exports and Python tests |
| [`reports/`](reports/) and [`notebooks/`](notebooks/) | Measurements, verification evidence and research notebooks |
| [`docs/`](docs/) | Phase guides, architecture, runbooks and portfolio materials |

Run `python -m ruff check .`, `python -m ruff format --check .` and `python -m pytest -q` in the pinned environment. GitHub Actions builds and tests the web workspace and publishes the static replay to Pages.

## Portfolio and interview resources

- [Master study guide](docs/learning/LIVELENS_MASTER_STUDY_GUIDE.md)
- [Interview kit and seven-day revision plan](docs/learning/PHASE_5_INTERVIEW_KIT.md)
- [Slide-ready presentation with speaker notes](docs/portfolio/LIVELENS_PRESENTATION.md)
- [Phase 5 completion report and limitations](reports/phase5/COMPLETION_REPORT.md)

LiveLens is a portfolio project built with AI assistance. The local environment is intended for a trusted workstation. Source credentials, model binaries and generated live datasets stay outside the repository.
