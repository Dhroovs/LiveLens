# Phase 1 interview preparation

## 1. How does a Hacker News item reach Bronze?

The adapter polls recent story IDs, retrieves unseen items, maps fields, and returns a checkpoint. The engine validates the contract, filters topics, stages a batch and writes JSONL and Parquet.

## 2. What is the event ID based on?

SHA-256 over the source name and source record identifier.

## 3. Why retain a content hash?

It provides a fingerprint of the normalized title and text independently of source identity.

## 4. What happens when a source edits a post?

An already accepted source identity is treated as a duplicate. Update capture would need a versioned change policy.

## 5. Why are publication and ingestion time separate?

One measures event time at the source, and the other measures arrival at LiveLens.

## 6. How are timestamps represented?

Pydantic validates time zone awareness and converts to UTC. Parquet uses a typed UTC timestamp.

## 7. How do null publication dates behave?

They can be accepted when unavailable and are excluded from publication delay calculations.

## 8. How do you avoid AI matching chair?

Topic matching uses escaped keywords bounded by non-word characters.

## 9. Why is the source snapshot separate?

It preserves selected original fields and can include records excluded by the topic filter.

## 10. What does quarantine retain for live records?

The failure reason and source identity when available. Synthetic failures can retain their fixture payload.

## 11. What happens if Reddit credentials are absent?

Readiness shows Reddit unavailable. An all-source run can still poll the other enabled sources.

## 12. How does Hacker News avoid fetching an unchanged window?

SQLite stores the completed recent IDs from the last successful cycle.

## 13. Can the Hacker News window miss records?

Yes. If the polling client is down long enough for stories to drop out of the configured window, it has no complete historical backfill.

## 14. What happens if one RSS feed is malformed?

The other configured feeds can still contribute. The RSS cycle fails only when all configured feeds fail.

## 15. When does the HTTP client retry?

It retries transient network errors, HTTP 408, 429 and 5xx within the attempt budget.

## 16. What bounds memory use?

Each source fetch is limited by its configured listing size, and the engine slices the input into configured batches.

## 17. How is source concurrency bounded?

A ThreadPoolExecutor limits simultaneous live fetch work. The engine processes results and stages writes serially.

## 18. What happens when the user presses Ctrl+C?

The stop event interrupts pacing and retry waits. In-flight requests finish or time out, and completed batches remain durable.

## 19. What happens if SQLite stages a batch and Parquet fails?

The pending batch stays in SQLite and is retried with the same paths on the next ingestion or replay.

## 20. Why do you write IDs and pending records together?

The transaction prevents a deduplication reservation without a recoverable payload.

## 21. What if the process exits after file writes and before clearing the batch?

Recovery reuses the same artifact keys and rewrites the same stored data.

## 22. Does this guarantee exactly-once delivery?

Consumers may observe a partially published multi-file batch. Stable paths and the local ledger reduce duplicate artifacts within one configured destination.

## 23. Why keep JSONL and Parquet?

JSONL helps replay and debugging. Parquet supports typed analytical queries and compression.

## 24. What limits the SQLite design?

Its single writer and local ownership limit horizontal scaling. Long writes hold the publication lock.

## 25. What is the role of the EventSink protocol?

It defines byte publication and a health operation. Phase 2 can reuse validation and state while introducing an event-level publisher.

## 26. How would a Kafka consumer recover?

It would use offsets and durable checkpoints, and an idempotent downstream sink would handle reprocessing.

## 27. How should AI features be represented later?

Store predictions in an enrichment contract linked by event ID and include model and processing versions.

## 28. What does the benchmark measure?

Throughput includes local validation, SQLite and artifact writes. The per-record latency sample covers validation only.

## 29. Why do synthetic publication delays look large?

The simulator deliberately uses a fixed timestamp anchor. Benchmark latency uses a monotonic processing timer.

## 30. How would you handle growth?

Introduce broker-backed ingestion, distribute stream processing and compact small files according to measured workloads.

## 31. How can a deletion be honored?

Find the record by source identity, remove it from affected partitions and snapshots, and apply a suppression strategy before replay.

## 32. What would you change about MinIO credentials for production?

Use least-privilege credentials, managed secrets and the target environment's secure endpoint and access controls.
