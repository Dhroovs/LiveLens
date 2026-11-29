# AI architecture

```mermaid
flowchart LR
    A[Phase 2 validated topic] --> W[Independent AI worker]
    B[Bronze or Silver] --> W
    M[Versioned models and label contracts] --> W
    W --> O[PostgreSQL or SQLite outbox]
    O --> S[Enriched Silver Parquet]
    O --> V[pgvector by model revision]
    O --> K[Enriched Kafka and AI DLQ]
    O --> Q[Review queue]
    Q --> F[Independent feedback ledger]
    O --> D[Drift and coverage reports]
    V -.-> R[Phase 4 evidence retrieval]
```

```mermaid
flowchart LR
    D[Versioned TweetEval files] --> N[Split-aware normalization and deduplication]
    N --> T[Train and cross-validation folds]
    N --> C[Validation calibration]
    N --> E[Held-out evaluation]
    T --> H[Hash-addressed candidate artifacts]
    C --> H
    H --> M[MLflow experiment tracking]
    E --> M
    H --> P[Explicit champion promotion]
    P --> W[AI worker and local API]
```

```mermaid
erDiagram
    AI_MODEL_VERSIONS ||--o{ AI_PREDICTIONS : identifies
    AI_BATCHES ||--o{ AI_PREDICTIONS : stages
    AI_PREDICTIONS ||--o{ AI_FEEDBACK : reviewed
    AI_PREDICTIONS ||--o| AI_VECTORS : embeds
```

The [prediction JSON Schema](ai-prediction.schema.json) is versioned independently of Event v1.0. A prediction ID hashes event, task, model revision and inference stage. Failed attempts retain a distinct identity so successful enrichment can coexist later. The canonical source event stays in Phase 2. A prediction can reference a source event while remaining usable in an offline fixture warehouse.

Database writes precede Parquet publication and Kafka acknowledgements. A worker commits input offsets after those operations. Recovery finds pending batches in PostgreSQL and rewrites deterministic Parquet keys. An interruption after broker acknowledgement can cause output redelivery, so downstream consumers should deduplicate by prediction ID. The local SQLite mode assumes one archive writer. A bad input record is routed to the AI DLQ without emitting its raw payload.

Kafka topic suffixes `events.ai.enriched.v1`, `events.ai.dlq.v1`, `events.ai.feedback.v1`, `events.ai.metrics.v1` and `events.ai.anomalies.v1` use the Phase 2 namespace. The independent worker publishes enriched, DLQ and metrics topics. Feedback and anomaly topics are reserved for the next integration of review and analytical outputs.

The vector search result contains only stable identifiers, source, time and similarity. Phase 4 can resolve IDs to approved source references, associate evidence with a topic or time range and include model revision, freshness and confidence in a cited response.
