# ADR 0001 file publication and SQLite

**Decision.** Write batched JSONL and compressed Parquet to the same ingestion partitions. Stage accepted IDs and payloads in a single SQLite transaction before writing files or objects. Scope the ledger to the configured output destination.

**Alternatives.** Writing files before reserving IDs simplifies state but can create additional artifacts on retry. Reserving IDs without a recoverable payload can skip events after failure. One format would reduce storage and publication cost but would remove either human-readable replay or typed columnar scans.

**Trade-offs.** Recovery republishes a pending batch with its existing keys. Local replacement keeps partially written individual files out of normal reads. A batch can still be partially visible across its files, and external readers have no transactional manifest. SQLite uses a single writer and holds its lock through the batch write. Source listings may have already aged out before a failed fetch can be retried. These constraints preclude an end-to-end exactly-once guarantee.
