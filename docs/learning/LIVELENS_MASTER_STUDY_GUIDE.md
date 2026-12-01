# LiveLens master study guide

Follow a signal from ingestion to the interface. Start with the data contract, run the browser demo, then connect each visible output to the code that produces it.

| Technology | Mental model and LiveLens use | Input, output and failure | Interview question |
| --- | --- | --- | --- |
| Python | A workshop for data processing. `schema.py` validates source events and `engine.py` runs ingestion. | Source payloads become versioned events. Invalid records are quarantined and another source can keep running. | Why use schemas? They enforce the fields that downstream code depends on. |
| SQL | Ask a structured question of tabular data. `warehouse/models/` contains the Gold definitions. | Silver facts become grouped source, topic and model views. Broken assumptions surface in dbt tests. | Why use parameter binding? Values stay separate from the SQL statement. |
| Kafka | A durable ordered log per partition. `streaming/kafka.py` handles publication and consumers. | Outbox events reach raw topics. A failed acknowledgement leaves retryable work. | Does Kafka guarantee global order? Its order is per partition. |
| PostgreSQL | A transactional analytical ledger. `streaming/database.py` records Silver facts and receipts. | Batch writes add rows and receipt metadata. Transactions and uniqueness support recovery. | What does a unique constraint protect? Duplicate keys cannot silently create additional facts. |
| Hugging Face | A catalogue of model and tokenizer artifacts. `ai/models.py` loads pinned local revisions. | Text becomes inputs and predictions or embeddings. Missing local artifacts limit the available profile. | Why pin a revision? The same identifier reproduces the artifact used in evaluation. |
| NLP | Convert words to structured signals. `ai/inference.py` runs multiple prediction tasks. | Text becomes sentiment, entities and other labels. Short, sarcastic and unfamiliar text can reduce quality. | How do you evaluate sentiment? Use held-out examples and metrics such as macro F1. |
| RAG | An open-book question workflow. `intelligence/retrieval.py` and `copilot.py` retrieve excerpts and validate citation IDs. | A question becomes ranked evidence and an answer. Empty search can lead to abstention. | Does citation validation prove truth? It verifies that cited IDs came from retrieval. |
| FastAPI | A typed counter between the browser and analytics. `intelligence/api.py` exposes request and response schemas. | JSON requests become results or HTTP errors. Payload bounds and validated schemas keep the contract predictable. | What is OpenAPI? A machine-readable description of the HTTP interface. |

## Advanced components

- Spark Structured Streaming processes micro-batches. Watermarks bound event-time state and checkpoints support recovery. Inspect `streaming/spark.py`.
- Airflow schedules interval work and retries bounded failures. Inspect `orchestration/dags/` and follow the snapshot ID through validation and reporting.
- dbt compiles SQL views and runs data tests. Compare the grain of source totals with topic memberships.
- MLflow tracks model experiments and artifacts. Compare model metrics on the same held-out population before drawing conclusions.
- Docker Compose assembles local services and volumes. Check profiles individually before attempting the full stack.
- Prometheus samples operational counters. Grafana visualizes series. Follow `observability/` and compare a missing scrape with an empty data interval.
- React renders typed data and Vite produces the static bundle. GSAP handles the landing reveal, and prefers-reduced-motion skips it.

Read the [end-to-end data flow](livelens-end-to-end-data-flow.md) and [Phase 5 guide](../phases/phase-5.md). Rehearse each interview answer aloud using one file and one failure example.
