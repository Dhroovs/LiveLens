# LiveLens Phase 4 completion report

Phase 4 has a locally verified intelligence and operations stack. The evidence and warehouse demonstrations use different synthetic inputs. The complete Phase 4 brief also describes larger experiments and deployment profiles. Their verification status appears below.

## Verification

| Area | Observed result |
| --- | --- |
| Previous phases | Native WSL Kafka and Spark processed 12 events. The independent AI worker published 108 predictions. A second consumer pass published zero new predictions. pgvector 0.6.0 returned four filtered hits for each of three topic probes |
| Gold | dbt built three PostgreSQL views and passed 10 tests. Source totals reconciled with the Silver fact table |
| Gold reader | Three named analytical queries returned 10 topic rows, one source row and two date rows in the test warehouse. The temporary reader was denied access to Silver |
| Archive and reporting | Five Bronze records yielded five versioned evidence chunks and a repeatable daily report with five events |
| Airflow | Evidence and Gold DAGs completed locally. In a recovery drill, a failed refresh entered `up_for_retry`. After fixture restoration, the retry completed quality checks and published a five-event historical report |
| Quality | Great Expectations passed four checks on the clean snapshot. The injected duplicate failed uniqueness and returned exit status one. The in-process validator also rejected a future-dated fixture |
| Monitoring | Prometheus and Grafana both returned 17 observed API requests. The provisioned dashboard had three panels. After the API stopped, `LiveLensUnavailable` reached firing |
| Research and API | A bounded research run compared topics, retrieved evidence and checked citations. A CPU-backed API call returned the expected 40-megawatt result. API tests covered follow-up context, SSE completion, chart validation and request metrics |
| Security | Invalid citation IDs produced no accepted generated answer. A simulated provider outage returned the explicit unavailable status. Tests rejected write statements, metadata reads and unsupported SQL phrases |
| Tests | Ruff lint and formatting passed. Windows and WSL offline runs each reported 46 passed and five skipped. The WSL run with Kafka, Spark, PostgreSQL and cached AI models reported 50 passed and one skipped. MinIO was the remaining integration skip |

See the [streaming audit](upstream-stream-audit.json), [monitoring results](observability.json) and [Phase 5 contract](../../docs/architecture/phase4-openapi.json).

## Retrieval and model lab

The latest run used SmolLM2-360M-Instruct revision `a10cc1512eab`, the existing MiniLM embedding revision `1110a243fdf4`, and the MS MARCO MiniLM cross-encoder revision `233902d25c44`. The evaluation contains four independently specified expected facts over five synthetic records. Each configuration ran the four questions five times. Retrieval timings include repeated-query caching by the existing Phase 3 embedding model.

| Retrieval path | Hit rate at 3 | MRR at 3 | Median per query |
| --- | ---: | ---: | ---: |
| Lexical | 1.00 | 1.00 | 0.042 ms |
| Dense MiniLM | 1.00 | 1.00 | 0.080 ms |
| Hybrid | 1.00 | 1.00 | 0.342 ms |
| Hybrid with cross-encoder | 1.00 | 1.00 | 45.206 ms |

The unconstrained model produced zero usable citation responses. A constrained experiment with an abstention option abstained on all four. The current model selects one of the supplied quotations. It returned four valid citation IDs, two relevant citations and two expected answers. Cold elapsed time was about 10.05 seconds, and the following requests took 0.80–1.10 seconds. This fixture measures execution and illustrates a relevance failure. It cannot establish general retrieval or answer quality. [Measured results](local-model.json) · [Latency chart](latency.png) · [Model card](https://huggingface.co/HuggingFaceTB/SmolLM2-360M-Instruct) · [Reranker model card](https://huggingface.co/cross-encoder/ms-marco-MiniLM-L6-v2)

## Scope and verification gaps

- The small CPU model's constrained quotation path works. Freeform grounded output needs a stronger locally cached model and a repeat of the answer and injection evaluations. The optional Ollama adapter has no live model result from this run.
- The agent workflow uses registered steps and one bounded generation call. Multi-agent autonomy, graph-enhanced retrieval and semantic response caching are deferred. The graph currently contains topic/source edges. Query decomposition and alternate embeddings need a larger independently judged corpus.
- The API streams a validated final event and a terminal event. It has no token stream, durable conversation memory, account isolation or production authorization. Phase 5 can use OpenAPI to wire the first client and implement ownership and access control.
- Text-to-SQL uses named intents and fixed parameterized statements. Arbitrary generated SQL, AST validation of arbitrary model output and analytical joins over user-supplied schemas are outside the verified path.
- The two Airflow DAGs cover evidence, validation, reports and warehouse build. The brief's broader DAG catalog, scheduler load tests and a permanently running Airflow deployment remain open. The report engine supports closed intervals up to 31 days. Dedicated weekly, topic, anomaly and model report templates remain open.
- The Gold models are views. Incremental materialization, event retention and backfill at production volume need separate measurement. The Phase 3 pgvector event index and Phase 4 chunk index run independently.
- The dashboard was provisioned and queried through Grafana's API. The verification does not include a browser screenshot, six dashboards, distributed LLM tracing, operational SLO burn-rate rules, or external notifications. The seven Compose configurations passed Docker Compose v2.40.3 validation. Container image builds, starts and hosted deployments remain open because the verification host has no Docker daemon.
- The combined `--services` demonstration exited successfully on the native WSL stack. It ran the streaming audit, local models, both Airflow DAGs, the recovery drill, Great Expectations, the Gold reader, monitoring and the offline regression suite in sequence.

## Reproduction

Use [the Phase 4 guide](../../docs/phases/phase-4.md) for setup. Application checks use Python 3.13 and the Phase 4 lock. Airflow 3.1.3 and the dbt/GX environment use WSL Python 3.12. The test host had an Intel Core Ultra 9 185H with 16 cores and 22 logical processors, about 15.4 GiB host RAM, 7.5 GiB WSL RAM, and about 65 GiB free on the workspace drive after downloads. Windows reported Intel Arc graphics. The experiments used CPU inference. The CPU model bundle alone contains about 725 MB of weights. Kafka, Spark, Airflow, dbt and Grafana may contend for resources when started together.

```bash
python -m ruff check .
python -m ruff format --check .
python -m pytest -q
python scripts/phase4_demo.py --root data/phase4-runtime/evidence
bash scripts/phase4_verify_services.sh model
bash scripts/phase4_verify_services.sh dbt
bash scripts/phase4_verify_services.sh airflow
bash scripts/phase4_airflow_recovery.sh
bash scripts/phase4_metrics_demo.sh
```

The verified WSL stack used the existing Java, Kafka, PostgreSQL and cached model setup described in [Phase 2](../../docs/phases/phase-2.md) and [Phase 3](../../docs/phases/phase-3.md). See the [operations runbook](../../docs/operations/runbooks.md) for ports and failures and the [Phase 5 handoff](../../docs/phases/phase-5-handoff.md) for deployment limits.

## Verified portfolio bullets

- Built content-addressed evidence snapshots and event-linked citations on a versioned Bronze contract.
- Implemented lexical, MiniLM dense, fused and cross-encoder retrieval with date, source and topic filtering.
- Evaluated local CPU inference and measured retrieval latency, citation validity and answer relevance independently.
- Added a FastAPI Copilot with bounded research steps, follow-up context and SSE response framing.
- Built read-only analytical endpoints using bound statements and a restricted PostgreSQL role.
- Built three dbt marts and passed 10 data tests, including Silver event reconciliation.
- Verified Airflow task recovery from missing input and generation of a five-event historical report.
- Scraped real request metrics with Prometheus, queried the provisioned Grafana datasource and verified an outage alert.
- Revalidated Kafka/Spark inference delivery and replay deduplication with the Phase 3 warehouse.
