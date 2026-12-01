<p align="center">
  <a href="https://dhroovs.github.io/LiveLens/"><img src="docs/portfolio/assets/livelens-showcase.svg" alt="LiveLens · Explore the signal. Follow the evidence." width="1040"></a>
</p>

<p align="center">
  <a href="https://dhroovs.github.io/LiveLens/#overview"><img alt="Explore live demo" src="https://img.shields.io/badge/Explore%20demo-F472B6?style=for-the-badge"></a>
  <a href="#product-gallery"><img alt="Browse product gallery" src="https://img.shields.io/badge/Product%20gallery-60A5FA?style=for-the-badge"></a>
  <a href="#how-it-works"><img alt="Follow the architecture" src="https://img.shields.io/badge/Architecture-2DD4BF?style=for-the-badge"></a>
  <a href="#last-minute-interview-cheat-sheet"><img alt="Open interview cheat sheet" src="https://img.shields.io/badge/Interview%20cheat%20sheet-FBBF24?style=for-the-badge"></a>
</p>

LiveLens turns public signals and synthetic events into a workspace for finding trends and tracing answers back to evidence. **Try it in the browser:** [compare topics](https://dhroovs.github.io/LiveLens/#topics), [search for solar](https://dhroovs.github.io/LiveLens/#search), or [inspect a Copilot citation](https://dhroovs.github.io/LiveLens/#copilot).

The public build uses synthetic replay and a recorded AI answer. The [local edition](#run-locally) adds FastAPI search and reporting, optional CPU inference, and the separately runnable engineering stack.

## Product gallery

<table>
  <tr>
    <td width="65%"><a href="reports/phase5/overview.png"><img src="reports/phase5/overview.png" alt="Intelligence overview with event volume, ranked topics, and sentiment"></a></td>
    <td width="35%"><a href="reports/phase5/mobile.png"><img src="reports/phase5/mobile.png" alt="Mobile workspace and navigation"></a></td>
  </tr>
  <tr><td><strong>Signal overview</strong> · Daily volume, ranked topics and sentiment.</td><td><strong>Mobile workspace</strong> · The same overview at 390 px.</td></tr>
</table>

<details>
<summary><strong>Open the landing page and topic exploration gallery</strong></summary>

| Landing page | Topic drill-down and comparison | Search results |
| --- | --- | --- |
| [![LiveLens landing page](reports/phase5/landing.png)](reports/phase5/landing.png) | [![Clean energy topic comparison](reports/phase5/topics.png)](reports/phase5/topics.png) | [![Solar megawatts search](reports/phase5/search.png)](reports/phase5/search.png) |

</details>

<details>
<summary><strong>Open the Copilot and reporting gallery</strong></summary>

| Dark-mode Copilot | CPU-generated answer | Interval report |
| --- | --- | --- |
| [![Extractive answer and evidence](reports/phase5/copilot.png)](reports/phase5/copilot.png) | [![SmolLM2 answer citing 40 megawatts](reports/phase5/cpu-answer.png)](reports/phase5/cpu-answer.png) | [![Generated UTC interval report](reports/phase5/report.png)](reports/phase5/report.png) |

</details>

<details>
<summary><strong>Open the operations and evaluation gallery</strong></summary>

| Pipeline health | Source coverage |
| --- | --- |
| [![Evidence pipeline and readiness](reports/phase5/pipeline.png)](reports/phase5/pipeline.png) | [![Observed sources and event counts](reports/phase5/sources.png)](reports/phase5/sources.png) |

| Model evaluation | Snapshot quality |
| --- | --- |
| [![Sentiment models compared by macro F1](reports/phase5/model-lab.png)](reports/phase5/model-lab.png) | [![Snapshot validation checks](reports/phase5/quality.png)](reports/phase5/quality.png) |

</details>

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
    classDef collect fill:#FCE7F3,stroke:#BE185D,color:#500724
    classDef stream fill:#DBEAFE,stroke:#1D4ED8,color:#172554
    classDef intelligence fill:#CCFBF1,stroke:#0F766E,color:#042F2E
    classDef explore fill:#FEF3C7,stroke:#B45309,color:#451A03
    class A,B,C collect
    class D,E,F stream
    class G,H,I,J,K,N,O intelligence
    class L,M explore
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

<details>
<summary><strong>See where things live in the repository</strong></summary>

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

</details>

## Portfolio and interview resources

- [Master study guide](docs/learning/LIVELENS_MASTER_STUDY_GUIDE.md)
- [Interview kit and seven-day revision plan](docs/learning/PHASE_5_INTERVIEW_KIT.md)
- [Slide-ready presentation with speaker notes](docs/portfolio/LIVELENS_PRESENTATION.md)
- [Phase 5 completion report and limitations](reports/phase5/COMPLETION_REPORT.md)

LiveLens is a portfolio project built with AI assistance. The local environment is intended for a trusted workstation. Source credentials, model binaries and generated live datasets stay outside the repository.

## Last-minute interview cheat sheet

**Memorize the five verbs: collect → stream → enrich → explain → present.**

### The five phases in plain English

| Phase | What goes in | What comes out | What to say |
| --- | --- | --- | --- |
| **1 · Collect** | Approved public records or synthetic events | Validated Bronze JSONL and Parquet, rejected records in quarantine, pending delivery in SQLite | “Python puts different source payloads into one event format and saves a replayable copy.” |
| **2 · Stream** | Events published to Kafka | Spark-validated Silver facts, PostgreSQL receipts and event-time aggregates | “Kafka carries the events. Spark processes them in small batches, and PostgreSQL records what was processed.” |
| **3 · Enrich** | Validated events and versioned models | Sentiment, other NLP labels and embeddings | “An independent worker adds model results. Each result keeps its model revision so we can compare versions or replay safely.” |
| **4 · Explain** | Bronze evidence and Silver facts with predictions | Searchable evidence, cited Copilot answers, Gold analytics and reports | “Hybrid search finds relevant records before the Copilot answers. Airflow schedules jobs, dbt builds analytical views, and monitoring shows when the API goes down.” |
| **5 · Present** | FastAPI responses or bundled synthetic replay data | React dashboard, topic comparison, search, reports and evidence cards | “The browser lets someone explore the data and click through to the evidence behind an answer. The public demo uses a replay and a recorded AI example.” |

### Flow map 1 · Follow one event

```text
Source or simulator
  │
  ▼
1. Python validates the event ── rejected records → quarantine
  ├─ saves the original validated event → Bronze archive
  └─ publishes from the SQLite outbox → Kafka
                                        │
                                        ▼
2. Spark validates, transforms and aggregates by event time
  ├─ writes Silver facts and processing receipts
  └─ publishes validated events
           │
           ▼
3. NLP worker adds versioned sentiment, labels and embeddings
           │
           ▼
4. dbt builds Gold views from Silver facts and predictions
           │
           ▼
5. FastAPI serves analytics → React dashboard shows trends
```

**Remember the layers.** Bronze is the replayable archive, Silver is the cleaned event data, and Gold is the analytical layer. **Remember the retry.** If Kafka publication fails, the SQLite outbox retains the pending work. If an Airflow refresh fails, the task can retry, and reports retain the snapshot ID used to build them.

### Flow map 2 · Follow one Copilot question

```text
Bronze archive → versioned evidence snapshot
                           │
Question from browser ──────┤
                           ▼
          Lexical + vector retrieval → ranked evidence excerpts
                           │
                           ▼
          Extractive response or optional local CPU model
                           │
                           ▼
          Validate citation IDs → answer + evidence cards
```

**Say this if asked what makes it RAG.** “The system retrieves evidence before generating a response, then checks that cited IDs came from the retrieved records. I can open the evidence to check whether it actually supports the answer.”

### 30-second answer to “Tell me about your project”

> LiveLens turns social signals into a dashboard and a searchable evidence archive. Python validates the inputs and saves a replayable copy. Kafka and Spark process the stream, and an independent NLP worker adds sentiment and embeddings. FastAPI serves a React workspace where I can compare topics or ask Lens AI a question and inspect its sources. The public demo uses synthetic replay, and the engineering stack runs locally.

### Five follow-up answers worth remembering

- **Why Kafka and Spark?** Kafka keeps an ordered log within each partition. Spark reads that log and handles transformations, micro-batches and event-time windows.
- **What happens on replay?** Stable event and prediction IDs let the writers recognize work already done. In the audit, 12 events produced 108 predictions, and a second pass produced zero new predictions.
- **How did you evaluate sentiment?** I compared macro F1 on the same 600 held-out English TweetEval examples. RoBERTa scored 0.707 and VADER scored 0.517. The demo dashboard uses VADER for its snapshot sentiment summary.
- **Does a valid citation mean the answer is correct?** Citation validation checks that the reference exists in retrieved evidence. In the four-question CPU benchmark, all four citation IDs were valid and two answers were correct.
- **What is live on GitHub?** GitHub Pages serves the React recruiter demo with synthetic replay, browser-side title search and a recorded CPU answer. The streaming services, database and inference run locally.

**If you have two minutes to demo it:** open **Overview → Clean energy → Semantic explorer**, search **solar**, and show the answer and supporting record in **Lens AI**. Close by explaining which parts were running locally and which parts the public replay demonstrates.
