# Phase 5 backend handoff

FastAPI on port 8094 exposes OpenAPI at `/docs` and machine-readable schemas at `/openapi.json`. See the [checked-in OpenAPI contract](../architecture/phase4-openapi.json) and an [executed CPU-backed example](../../reports/phase4/api-example.json).

| Route under /api/v1 | Contract |
| --- | --- |
| POST /copilot/chat | Query and optional conversation ID, filters and limit. Returns status, answer, request and conversation IDs, evidence citations, coverage, freshness, model and snapshot |
| POST /copilot/stream | Same input. SSE `answer` carries the chat response JSON and `done` closes the stream |
| POST /copilot/research | Chat request plus up to five topics and optional UTC dates. Returns comparison and the executed tool sequence |
| POST /search/hybrid | Query plus lexical, semantic or hybrid mode and metadata filters. Optional version selects an older snapshot |
| POST /analytics/query | Supported natural-language intent, result limit and snapshot or warehouse backend |
| POST /analytics/chart | Analytics request. Returns a bounded bar or line spec with label/value data |
| POST /reports/generate | UTC start and end query parameters. Returns a deterministic report ID and series |
| GET /reports/{report_id} | Reads a persisted report by its 64-character lowercase hex ID |
| GET /knowledge-graph | Weighted edges between topics and source names |
| GET /quality/overview | Event/chunk counts, future and unclassified event counts, quality rate |
| GET /system/health | Snapshot readiness and whether a generation provider was configured |

Use the generated OpenAPI types in the Phase 5 API client, and treat provider errors, insufficient evidence and empty intervals as distinct UI states. Use [the design system](../design-system.md). Display the selected evidence text, source, timestamp and external URL when present. Keep report intervals and time zones visible. A user-facing deployment requires authentication, conversation ownership, rate limiting, retention and egress policy, and safe rendering of model and source content.

The Gold views are `gold_daily_sources`, `gold_daily_topics` and `gold_model_daily`. The in-memory snapshot has a separate event population. Expose data coverage alongside analytics so readers can identify which population a query represents.

A free static frontend and a small evidence fixture make a realistic demonstration. Kafka, Spark, Airflow, PostgreSQL and model inference need separate provisioning or local WSL hosting. Bring up authenticated application endpoints first, then dashboard and Copilot views, then deployment verification. See [measured limitations](../../reports/phase4/COMPLETION_REPORT.md).
