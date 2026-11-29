# Phase 1 ingestion and engineering foundation

LiveLens polls public sources and lands validated events in an open-format lake. The offline simulator exercises the same validation, persistence and quarantine path.

| Module | Responsibility |
| --- | --- |
| `config.py` | Loads environment overrides and validates the three YAML files |
| `connectors.py` | Maps Reddit, Hacker News and RSS payloads, handles bounded retries and generates offline fixtures |
| `schema.py` | Defines Event v1.0, UTC conversion, identity and topic matching |
| `engine.py` | Schedules source polls, validates records, isolates failures and tracks run metrics |
| `state.py` | Persists source status and checkpoints, deduplication IDs and pending work |
| `storage.py` | Writes local atomic files or S3-compatible objects with a shared partition layout |
| `cli.py` | Exposes health checks, ingestion, replay, inspection and structured logs |
| `benchmark.py` | Runs isolated local workloads with fixture errors and duplicates |

Configuration errors stop startup. Live connectors map selected source fields and keep a minimized public snapshot. Pydantic validates the mapped fields. Topic filtering then controls which valid live events reach Bronze. The raw zone can keep snapshots for valid records that did not match the configured topics. Invalid events generate quarantine entries, and SQLite removes repeated source identities from Bronze before publication. Source status and any checkpoint update after a successful polling cycle.

JSONL and Parquet carry the same validated event IDs. The canonical JSON contract uses an object for `source_metadata`, while Parquet encodes it as JSON text to handle heterogeneous source fields. Replay reads Bronze JSONL, preserves original ingestion timestamps and applies validation and deduplication again. To replay into a separate destination, set a new data directory and pass the original Bronze directory as the replay argument.

Metrics are per process. Publication delay compares source event time with ingestion time and can be affected by clock skew, old posts and simulation fixtures. The benchmark measures local validation latency and total pipeline throughput separately. After restart, `stats` shows persistent counts and source health. A pending batch may reserve event IDs before its files are visible.

See the [contract and retention notes](../architecture/data-contract.md), [storage decision](../decisions/0001-bronze-and-outbox.md), and [Phase 2 handoff](phase-2-handoff.md).
