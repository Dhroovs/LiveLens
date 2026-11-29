# Phase 3 AI integration handoff

Use the `events.validated.v1` topic or Silver Parquet as the ingestion boundary. Each output carries Event v1.0 under `event` plus normalized text, original source timestamps, Kafka coordinates, processing time and a stable event key. Source publication time can be null. Synthetic labels are fixture values.

1. Add a new consumer group and a separately versioned enrichment contract. Preserve the Silver schema and add no AI work to the core Spark callback.
2. Use `event_id`, model family, model version and inference stage as the durable inference identity. Record inference time, model artifact or MLflow run, data/feature version, confidence where calibrated and explicit status.
3. Establish a reproducible VADER baseline, then compare with RoBERTa and fine-tuned transformer runs. Evaluate the actual output against labelled held-out data before exposing predictions.
4. Add emotion recognition, NER, topic modelling and sentence-transformer embeddings as separately tracked outputs. Heavy inference can use a bounded asynchronous service or scheduled batch jobs reading Silver.
5. Build anomaly detection and forecasting over warehouse windows with late-arrival policy and backfill evaluation. Keep inference failures separate from source validation failures.
6. Reconcile consumer offsets and completed outputs using event identifiers. Verify approved source usage before retaining content or applying models.

Phase 2 results and blockers are recorded in the [completion report](../../reports/phase2/COMPLETION_REPORT.md). Keep the [design direction](../design-system.md) for Phase 5. Pipeline Explorer can consume the measured fields in the metrics topic and `stream status`.
