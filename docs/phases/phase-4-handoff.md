# Phase 4 orchestration and evidence handoff

Use Phase 3's `ai_predictions`, `ai_vectors` and enriched Parquet records as separate versioned evidence sources. Keep Event v1.0 and stable prediction IDs. Read the [completion report](../../reports/phase3/COMPLETION_REPORT.md) before relying on optional runtime features.

1. Orchestrate bounded jobs for trends, topics, anomaly alerts, forecasts and drift with explicit data intervals and idempotent output identities.
2. Validate enrichment coverage, foreign keys, same-revision dimensions, review rates and delayed consumer offsets. Reconcile Kafka acknowledgements with warehouse completion and file delivery.
3. Retrieve event IDs using exact vector search with revision and metadata filters. Fetch approved source references from the Phase 2 warehouse, include freshness and confidence, and build an evidence object before introducing generative answers.
4. Add hybrid search, recall judgements and approximate indexes only after measuring a larger evaluation corpus. Treat small synthetic retrieval metrics as a fixture check.
5. Export health and throughput to Prometheus and inspect errors and latency in Grafana. Keep individual content out of metrics. Use compatible model and population cohorts for monitoring.
6. Use timestamped human corrections as candidate labels in a separate review process. Evaluate a new model, observe coverage and promote explicitly before altering a consumer profile.

The local FastAPI lab exposes health, models, predictions, embeddings, search, experiments, drift and feedback. The production-app authentication and UI scope remains Phase 5. The existing design direction is in [the design system](../design-system.md).
