# Phase 4 local guide

Phase 4 adds evidence snapshots, retrieval, a Copilot, warehouse marts and operational tooling. The walkthrough uses synthetic records and runs locally.

## Offline quick start

From PowerShell in the repository root:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-phase4.txt
.\.venv\Scripts\python.exe -m pip install --no-deps -e .
.\.venv\Scripts\python.exe scripts/phase4_demo.py --root data/phase4-runtime/evidence
.\.venv\Scripts\python.exe -m livelens.cli intelligence --root data/phase4-runtime/evidence serve
```

On Linux or WSL use `.venv/bin/python` in the same commands. FastAPI documentation opens at http://127.0.0.1:8094/docs. Use the local OpenAPI page to send a Copilot request or an analytics query. With no generation provider configured, Copilot returns matched titles and citations with status `extractive`.

```bash
.venv/bin/python -m livelens.cli intelligence --root data/phase4-runtime/evidence search "solar panels"
.venv/bin/python -m livelens.cli intelligence --root data/phase4-runtime/evidence ask "What did solar panels supply?"
.venv/bin/python -m livelens.cli intelligence --root data/phase4-runtime/evidence query "top topics"
.venv/bin/python -m livelens.cli intelligence --root data/phase4-runtime/evidence report 2026-01-01 2026-01-02
```

Use `intelligence index PATH` to build against a bounded local Bronze partition and use `quality` before enabling downstream jobs. The demo uses its own Bronze fixture and should be run with an isolated root.

## Local inference and retrieval

WSL Linux x86-64 with Python 3.13 is the tested application target. Install `requirements-phase3-transformers.txt` and a compatible CPU PyTorch 2.8.0 wheel in the app environment. Reuse the Phase 3 MiniLM artifact when enabling dense retrieval.

```bash
bash scripts/phase4_install.sh model
export LIVELENS_JOB_PYTHON="$PWD/.venv/bin/python"
bash scripts/phase4_verify_services.sh model
export LIVELENS_LOCAL_MODEL="$PWD/data/phase4-runtime/smollm"
export LIVELENS_PHASE4_DENSE=1
"$LIVELENS_JOB_PYTHON" -m livelens.cli intelligence --root data/phase4-runtime/evidence serve
```

SmolLM2 selects a bounded evidence quotation locally. The optional Ollama adapter accepts a model name in `LIVELENS_OLLAMA_MODEL` and connects to port 11434 on IPv4 loopback. Start Ollama separately and select a model already available locally. Output format and citation checks fail closed. [SmolLM2 model card](https://huggingface.co/HuggingFaceTB/SmolLM2-360M-Instruct)

## Orchestration and monitoring

Start the existing Kafka, Spark and PostgreSQL stack using the [Phase 2 guide](phase-2.md). Migrate both warehouse schemas and produce predictions using the [Phase 3 guide](phase-3.md). Airflow and dbt use isolated WSL Python 3.12 environments. Install `uv` if it is unavailable.

```bash
bash scripts/phase4_install.sh airflow
bash scripts/phase4_install.sh dbt
bash scripts/phase4_verify_services.sh dbt
bash scripts/phase4_verify_services.sh airflow
bash scripts/phase4_observability.sh install
bash scripts/phase4_metrics_demo.sh
```

Set the existing warehouse credentials and port in the shell before running dbt or Airflow. Set `GF_SECURITY_ADMIN_PASSWORD` to a local secret for persistent Grafana. The metrics demo uses an isolated Grafana data directory and deliberately stops its own API to verify an alert. Start persistent Prometheus and Grafana in separate shells with `bash scripts/phase4_observability.sh prometheus` and `bash scripts/phase4_observability.sh grafana`. Their loopback ports are 9090 and 3000 respectively. See [the orchestration guide](../architecture/data-orchestration.md) for local Airflow UI configuration.

Run Ruff and pytest from the app environment. Keep live sources, model weights, content snapshots, secrets, database files and service work directories outside Git. The verification outputs in [reports/phase4](../../reports/phase4) use synthetic fixtures and summarize measured results.


Run the combined shell demo with `bash scripts/phase4_full_demo.sh`. The optional `--services` run expects the existing Kafka/Spark configuration, PostgreSQL, the Phase 3 model cache and the Phase 4 runtimes installed. It uses a local demonstration database and requires a role that can create a temporary read-only verification account. Use a dedicated database when testing grants.

After building the Gold views, provision a local `livelens_gold_reader` account with a password from your secret store and apply [warehouse reader grants](../../warehouse/reader.sql) as the warehouse owner. Set `LIVELENS_GOLD_READ_DSN` in the API process and use `"backend": "warehouse"` for a supported natural-language query.

Use the Python in `data/phase4-runtime/dbt/bin` to run `scripts/phase4_quality.py` against an addressed JSON snapshot. The optional `--inject-duplicate` fixture should exit with status one and report a failed uniqueness expectation.

To reproduce cross-encoder evaluation, run `bash scripts/phase4_reranker_install.sh`, set `LIVELENS_PHASE4_RERANKER="$PWD/data/phase4-runtime/reranker"`, and rerun the model benchmark. Set `"rerank": true` in a search request to apply it to up to ten candidate events.

## Compose profiles

The optional overlay uses the existing network and Phase 2/3 service definitions. Seed the synthetic snapshot before starting the intelligence API. Fill the local credentials required by the selected services in `.env`, including `GF_SECURITY_ADMIN_PASSWORD` for Grafana.

| Profile flags | Services |
| --- | --- |
| `--profile core` | Existing Kafka and PostgreSQL |
| `--profile streaming` | Existing Spark and core services |
| `--profile core --profile ai` | Existing inference worker and core services |
| `--profile genai` | Copilot and retrieval API |
| `--profile core --profile orchestration` | Airflow standalone and its warehouse dependency |
| `--profile observability` | Intelligence API, Prometheus and Grafana |
| `--profile full` | All services, including Airflow on port 8084 |

```text
docker compose -f docker-compose.yml -f docker-compose.ai.yml -f docker-compose.phase4.yml --profile observability up -d
docker compose -f docker-compose.yml -f docker-compose.ai.yml -f docker-compose.phase4.yml --profile observability down
```

Set `LIVELENS_PHASE4_WITH_TRANSFORMERS=1` at build time and `LIVELENS_COMPOSE_LOCAL_MODEL=/app/models/smollm` at startup for CPU inference after downloading the model. Select profiles in stages when memory is constrained. The verification host used the native WSL path. Container builds and starts still need a Docker daemon and local verification. [Docker Compose profiles](https://docs.docker.com/compose/how-tos/profiles/)
