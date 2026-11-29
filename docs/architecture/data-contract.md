# Event contract and source retention

Event v1.0 separates source publication time from arrival at LiveLens. Both use UTC. A missing publication time is allowed. An invalid or naive timestamp is rejected. Event identity is a SHA-256 hash of the JSON representation of the source and its record ID. The content hash uses the normalized title and content. Synthetic sentiment and emotion are explicit fixture metadata. The [JSON Schema](event.schema.json) defines the machine-readable shape. Pydantic additionally checks identity and content hashes and enforces UTC conversion. See the [valid sample](../../data/samples/valid-event.json) and the [invalid timestamp sample](../../data/samples/invalid-event.json).

The engine stores source-derived content locally for development. Keep live data out of Git, use a dedicated development directory or bucket, and restrict access. The raw archive retains the selected source fields with a lineage ID. Quarantine retains synthetic fixture payloads and only limited identifiers for live errors. RSS stores titles, dates, links and a feed-supplied excerpt of at most 2,000 characters. It does not fetch article pages. Hacker News and Reddit avoid author fields and comment bodies.

| Source | Development retention and deletion procedure |
| --- | --- |
| Simulator | Keep until the demo is complete. A demo directory can be discarded as a unit. |
| Hacker News | Review weekly, remove stale demo partitions and remove deleted or withdrawn material on discovery. |
| RSS | Keep short-lived demo snapshots. Check each publisher's feed conditions before enabling it and remove content on request. |
| Reddit | Enable only with approval and a deletion process that meets the approved terms. The Phase 1 adapter does not synchronize upstream removals. Remove deleted content and associated fields from raw, Bronze, quarantine, pending payloads and backups under the applicable terms. |

Retention is manual in Phase 1. Stop ingestion before purging. Locate events by source and source record ID. For selective deletion, rewrite affected JSONL and Parquet partitions without the matching records and remove corresponding snapshots and quarantine entries. Inspect pending work and backups as part of the purge. For small development runs, discard the isolated dataset and its state together. A selective purge can keep a non-content suppression identity where the source permits it, since replaying old archives could otherwise restore removed data. Verify the purge before resuming ingestion. Enforce a source-appropriate automated lifecycle before operating a long-running deployment.

For Phase 3, add a separate enrichment record keyed by `event_id`, with model version, prediction time and feature version. Keep the Bronze contract stable. Treat additive optional fields as compatibility decisions and reserve a new major contract for breaking changes.
