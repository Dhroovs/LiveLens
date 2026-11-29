# Evidence and Copilot architecture

```mermaid
flowchart LR
    A[Bronze Event v1.0] --> B[Versioned evidence snapshots]
    B --> C[Lexical and MiniLM retrieval]
    C --> D[Rank fusion and optional reranking]
    D --> E[Local model or extractive response]
    E --> F[Citation validation]
    F --> G[Copilot API]
    B --> H[Interval reports and quality checks]
    I[Silver facts and predictions] --> J[PostgreSQL Gold views]
    J --> G
    G --> K[Prometheus and Grafana]
```

Bronze Event v1.0 records become content-addressed local snapshots. Ingestion time substitutes for missing publication time. Each excerpt has up to 120 words with 20 words of overlap, bounded to 1,000 characters and 600 source words. Title length is capped at 500 characters. A primary topic is retained for portable snapshot analytics. The warehouse model preserves all topic memberships. A snapshot digest includes the normalized evidence payload, and a citation ID includes the event ID, event time and included chunk text. The snapshot pointer updates atomically after quality validation.

Lexical search uses bounded term counts with inverse frequency. Offline vector search uses character n-gram TF-IDF cosine for fuzzy text similarity. The dense configuration enables the Phase 3 MiniLM revision and exact cosine search over normalized chunk vectors. Phase 3 pgvector remains a separately verified event-level search path. Hybrid search uses reciprocal rank fusion with offset 60, source/topic/time filters and one result per event.

The model receives at most four bounded evidence rows. The local CPU adapter restricts generation to evidence choices and emits the exact selected excerpt or title. Selection can still be irrelevant. The Ollama adapter accepts structured freeform output. Both use an allowlist of evidence IDs, explicit failure states and narrow time and output bounds. ID validation establishes provenance. Claim-level entailment requires an additional check or review.

Conversation history stores up to two questions per random ID in process and evicts older IDs above 128. It is volatile and should only be used on loopback in this phase. SSE sends a validated final answer event followed by a terminal event. There is currently no partial text stream.

The research route runs a registered comparison, one search, and at most one generation call. The graph is a weighted topic/source projection. Analytics accepts a small set of named natural-language intents and compiles them to parameterized SQL. The SQLite path uses query-only and an authorizer. The PostgreSQL path uses a dedicated reader, explicit read-only transactions and a statement timeout.

Prompt and evidence are separate roles and structured fields. Treat document content and generated text as untrusted in all future clients. Render outputs as plain text and apply URL and authentication controls in Phase 5.
