# Phase 2 interview preparation

## 1. spark.py, replay.py

When is a nightly batch sufficient?

## 2. docker-compose.yml, streaming-architecture.md

Why can timeout outcomes be ambiguous?

## 3. kafka.py, spark.py

Why use a broker between ingestion and processing?

## 4. kafka.py, docker-compose.yml

Is Kafka the archive of record here?

## 5. docker-compose.yml

What happens when the sole broker goes down?

## 6. kafka.py

Why introduce a dedicated replay topic?

## 7. kafka.py

Can two partitions have the same offset?

## 8. spark.py, database.py

What does a committed offset usually mean?

## 9. kafka.py

When can LiveLens clear a pending producer batch?

## 10. commands.py, spark.py

Why commit after handling an item?

## 11. commands.py

What if four group members share three partitions?

## 12. docker-compose.yml

Why use a dedicated controller quorum in production?

## 13. docker-compose.yml

Does acks all create replicas?

## 14. kafka.py, configs/streaming.yaml

How can you recover beyond retention?

## 15. kafka.py

Is enqueueing a record a broker acknowledgement?

## 16. kafka.py

Do Kafka offsets order all events globally?

## 17. engine.py, database.py, silver.py

Where can message repetitions still occur?

## 18. commands.py

How would commit-before-processing become at most once?

## 19. spark.py, database.py

Why can consumer retries produce duplicates?

## 20. database.py, silver.py

Does an idempotent Kafka producer make the entire stream exactly once?

## 21. database.py, silver.py

Why key files by batch?

## 22. kafka.py, spark.py

Why can ordinary group lag mislead for Spark?

## 23. configs/streaming.yaml, spark.py, kafka.py

What if arrivals exceed capacity for hours?

## 24. spark.py

Does local mode prove cluster-scale throughput?

## 25. spark.py

What is the cost of per-row Python UDFs?

## 26. spark.py, database.py

Why are data sizes capped before driver-side writes?

## 27. spark.py

Why declare the JSON schema explicitly?

## 28. spark.py

Does withColumn immediately rewrite every row?

## 29. spark.py

Is toLocalIterator an action?

## 30. spark.py

Why keep stateful window queries separate from core?

## 31. configs/streaming.yaml, spark.py

What drives latency even with low traffic?

## 32. spark.py

Why keep both publication and ingestion?

## 33. spark.py

Is event-time delay the same as processing latency?

## 34. spark.py, configs/streaming.yaml

Can a record beyond the watermark still be stored?

## 35. spark.py

What happens at exactly 12:01:00 UTC?

## 36. spark.py

Can one record count in multiple windows?

## 37. spark.py

What trade-off does collect_set make?

## 38. spark.py

Why avoid reusing a checkpoint after changing state schema?

## 39. spark.py, replay.py

Should a transient PostgreSQL timeout go to DLQ?

## 40. replay.py

What stays stable on replay?

## 41. commands.py, database.py

How do you trace a validated record to Kafka?

## 42. silver.py

Should intentional duplicates count as missing?

## 43. storage.py, silver.py

Where would aggregate business metrics belong?

## 44. silver.py

Why still preserve the canonical event?

## 45. database.py, migrations/versions/0001_phase2.py

When might you choose a larger warehouse?

## 46. database-schema.md

What does fact grain mean?

## 47. database.py

Why are duplicate arrivals saved to receipts instead?

## 48. database.py

Why use a topic bridge?

## 49. database-schema.md

Does every fact need the same dimensions?

## 50. database.py

When is a sequential scan appropriate?

## 51. scripts/phase2_query_plan.py

What does ANALYZE add to EXPLAIN?

## 52. database.py

Does PostgreSQL's transaction include Parquet?

## 53. database.py

Why avoid incrementing a window total on batch retry?

## 54. migrations/env.py, migrations/versions/0001_phase2.py

Why freeze the revision independently of current metadata?

## 55. The Phase 1 outbox has pending IDs after a Kafka outage. How do you resume?

Use the same archive and broker namespace. Startup drains the persisted batch before source polling. Inspect the ledger to confirm it cleared.

## 56. A batch reached PostgreSQL but MinIO rejected its file. Which offset advances?

The failed callback leaves Spark's completion checkpoint unchanged. Restore storage and retry the same batch.

## 57. How do you measure throughput fairly?

Separate producer acknowledgement rate, end-to-end completion rate and per-event latency. Hold send rate and dataset size constant when comparing runs.

## 58. A valid but old event is missing from the five-minute volume view. What should you check?

Compare its event time with current query watermark, the window progress dropped-row counter and the event's presence in Silver.

## 59. Kafka has three partitions. Why might Spark still underutilize CPU?

Local master slots, Spark shuffle and the transactional driver callback can constrain parallelism separately from Kafka.

## 60. What evidence would justify changing batch size?

Look at input rate, batch duration, output lag, database duration and memory. Tune against measured completion and failure recovery.

## 61. Which PostgreSQL result indicates the pipeline accepted the same source record twice?

A GROUP BY source and source record ID with HAVING count greater than one. The unique constraint should keep that result empty.
