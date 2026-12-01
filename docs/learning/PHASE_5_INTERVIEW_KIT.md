# LiveLens interview kit

## Seven-day revision plan

| Day | Practice |
| --- | --- |
| 1 | Trace Python validation, Bronze output and quarantine. Diagram a failed source fetch. |
| 2 | Explain Kafka partitions, acknowledgement and a retry from the outbox. |
| 3 | Explain Spark event time, PostgreSQL keys and Gold aggregation. |
| 4 | Compare sentiment models and explain held-out macro F1. |
| 5 | Explain lexical and dense retrieval, rank fusion, citations and model limits. |
| 6 | Run the UI demo, Airflow retry walkthrough and observability example. |
| 7 | Deliver a two-minute demo and answer the questions below without notes. |

## Explanation scripts

**Thirty seconds.** LiveLens turns public or synthetic events into searchable social intelligence. Python validates and archives the inputs. Kafka and Spark transport and transform events, and the AI layer adds labels and embeddings. In the dashboard I can inspect trends or ask a question and open the evidence used in the response.

**Two minutes.** Start on the overview and show the snapshot label. Open a topic and follow its event count back to the feed. Search the evidence using the same terms, then open Lens AI and read a citation. Explain that the production-style local pipeline has separate ingestion, streaming, AI and orchestration boundaries. Show where a failed stream acknowledgement and a failed report refresh are recovered. End with the measured model limitation and the replay architecture.

**Technical deep dive.** Explain stable event IDs and the Kafka acknowledgement boundary. Discuss Silver receipts and Stage 3 prediction revisions. Contrast the Gold SQL views with the content-addressed evidence snapshot. Explain ranking, model context and returned citation IDs. Close with a monitored outage and the repeatable synthetic demo.

## Question bank

- What happens if the Kafka broker is down? The pending batch remains in the outbox. Retry preserves its identity.
- What is event time? When the event occurred. Processing time is when the system handled it.
- Why do replays need an isolated namespace? It keeps reprocessing independent of current consumers and checkpoints.
- How does the system handle duplicate IDs? Constraints, receipts and versioned prediction identities make reprocessing measurable and idempotent at those boundaries.
- Why a separate model revision? The same event can receive distinct predictions under different model versions.
- What does pgvector do? It adds vector operations and indexing to PostgreSQL. The Phase 4 chunk index is separate from the event-level pgvector path.
- Why hybrid retrieval? Lexical matching finds literal terms and vector search can surface related text. Rank fusion combines ordering.
- How do you prevent unsafe analytics SQL? The backend selects a fixed statement from a named intent, binds values and uses a read-only database boundary.
- How does the dashboard calculate sentiment? It scores each event's first chunk with VADER and groups the observed labels.
- What is verified in the public replay? Browser interaction uses synthetic snapshot data and a recorded CPU answer. Live processing requires local services.
- Why can a citation be valid and still unhelpful? The cited ID can exist while its text fails to answer the question.
- Where is model output trusted? React renders it as text, and the backend checks cited IDs against retrieved records.
- What does Airflow retry? A bounded task attempt. Idempotent data artifacts make retry safe.
- What does the outage alert mean? Prometheus failed to scrape the API for the configured window.

## Résumé and portfolio copy

- Built a React and TypeScript intelligence workspace backed by FastAPI with topic drill-down, sentiment analytics, search and cited Copilot responses.
- Revalidated a Kafka and Spark pipeline that produced 108 model predictions from 12 synthetic events and zero new predictions on replay.
- Implemented read-only Gold analytics across three dbt views with 10 data tests, Airflow retry recovery and Prometheus/Grafana outage verification.

**AI assistance.** AI helped implement, debug, verify and document the software. When presenting it, demonstrate the tested flows and explain why each design decision exists. Claim ownership of decisions you can explain and distinguish a measured result from a design target.
