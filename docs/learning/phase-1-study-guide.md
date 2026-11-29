# Phase 1 study guide

Implementation filenames below refer to `src/livelens/` unless a directory is shown.

## Data engineering

Building systems that deliver usable data. A shop consolidates sales from several branches.

LiveLens moves feeds into queryable Bronze partitions. See `engine.py`, `storage.py`.

**Interview question.** What does a data engineer optimize for?

Reliable, usable data with known quality and delivery behavior.

## Data ingestion

Moving records from a source into a system. A news reader pulls feed entries.

Connectors yield normalized fields and minimized snapshots. See `connectors.py`, `engine.py`.

**Interview question.** What is ingestion?

It is the first stage that retrieves and lands records for later use.

## API

A documented interface for one program to use another. A weather app requests a forecast over HTTPS.

Hacker News returns a list of recent IDs and JSON items. See `connectors.py`.

**Interview question.** Why use an API for ingestion?

It provides a supported interface with documented fields and request behavior.

## Polling

Checking a source repeatedly on a schedule. A mail client checks for new messages every minute.

Each live source gets a configurable next poll deadline. See `engine.py`, `configs/sources.yaml`.

**Interview question.** What controls freshness?

The polling interval plus source and processing delays.

## Rate limiting

A cap on how many requests a service will serve over time. A service returns HTTP 429 when a client sends too many requests.

The HTTP helper reads Retry-After and bounds inline waiting. See `connectors.py`.

**Interview question.** How do you handle a 429?

Respect the server's delay, retry within the allowed budget, or defer the poll.

## Exponential backoff

Increasing the wait after each failure. A client waits about 0.4, 0.8, then 1.6 seconds on successive retries.

The retry helper doubles the base delay and adds jitter. See `connectors.py`.

**Interview question.** Why add jitter?

It spreads retries over time so clients avoid retrying together.

## Data contract

A shared description of valid record fields and meaning. A receipt requires a transaction number and a currency.

Event v1.0 defines fields, identifiers and time semantics. See `schema.py`, `docs/architecture/event.schema.json`.

**Interview question.** What does versioning buy you?

Consumers can identify the contract a record follows and handle changes deliberately.

## Schema validation

Checking that a record matches a contract. A checkout rejects a missing amount.

Pydantic rejects missing titles, invalid timestamps, and inconsistent identity. See `schema.py`, `engine.py`.

**Interview question.** What happens to an invalid event?

It is stored in quarantine with a reason so ingestion can continue.

## Idempotency

Repeating an operation leaves the intended result the same. Retrying the same payment reference should preserve one payment.

Recovered writes reuse the batch's existing keys and bytes. See `state.py`, `storage.py`.

**Interview question.** What makes a retry safe here?

SQLite preserves the batch ID, and subsequent writes use its deterministic paths.

## Deduplication

Recognizing repeated records and keeping one accepted copy. An email index ignores a repeated message ID.

SQLite reserves the event ID under a primary-key constraint. See `schema.py`, `state.py`.

**Interview question.** Why deduplicate on identity?

Two records can share text while representing separate source posts.

## Data lake

Storage for datasets in open formats that different tools can read. An analyst and a batch job use the same Parquet partition.

Local disk or MinIO holds partitioned raw, Bronze and quarantine datasets. See `storage.py`.

**Interview question.** What makes the records portable?

JSONL and Parquet can be read without the ingestion application.

## Object storage

A service that stores bytes under a bucket and key. A photo is stored with the key photos/2026/example.jpg.

The S3 client writes partition paths as keys. See `storage.py`, `docker-compose.yml`.

**Interview question.** How do directories work in object storage?

The slashes are parts of a key and are commonly used as prefixes.

## MinIO

A server that provides an S3-compatible object API. A team tests bucket writes locally before using cloud storage.

Compose binds the server to localhost, and the CLI initializes the bucket. See `docker-compose.yml`, `storage.py`.

**Interview question.** What can you test with it?

Bucket access, object writes and reads using the S3 API.

## AWS S3

AWS's managed object storage service. A batch job keeps daily artifacts in an S3 bucket.

The MinIO adapter already uses S3 operations through boto3. See `storage.py`, `docs/phases/phase-2-handoff.md`.

**Interview question.** What changes when moving to AWS?

Use AWS IAM credentials and an appropriate endpoint and region, then verify behavior and cost.

## JSONL

A text format with one JSON object on each line. A script can inspect a log one record at a time.

Bronze JSONL supports inspection and replay, and quarantine uses JSONL. See `storage.py`, `cli.py`.

**Interview question.** When is JSONL convenient?

During debugging or replay when readable records are helpful.

## Parquet

A typed columnar file format for analytics. An analyst reads only topic and event time columns.

PyArrow writes compressed batches with UTC timestamp and list types. See `storage.py`, `scripts/analyze.py`.

**Interview question.** Why use Parquet for scans?

Column selection and compression can reduce how many bytes a query reads.

## Partitioning

Grouping data by fields in folder or object prefixes. Sales files are grouped by date and region.

Bronze groups records by source and UTC ingestion date and hour. See `storage.py`.

**Interview question.** Why partition by ingestion time?

It is available for every accepted event and makes arrival-time scans practical.

## Bronze layer

The first landed layer of a data lake. A retailer archives purchases before joining product data.

Bronze holds validated source-derived events, with snapshots in a related raw zone. See `engine.py`, `storage.py`.

**Interview question.** What transformation belongs here?

Do enough to preserve and validate the contract while leaving analytical enrichment to later layers.

## Quarantine

A separate destination for failed records. A warehouse sets damaged packages aside for inspection.

Invalid records get a rejection timestamp, category, reason and safe payload. See `engine.py`, `cli.py`.

**Interview question.** Why retain rejection reasons?

They help identify recurring defects without letting those records reach consumers.

## Docker

A way to run an application and its dependencies as a container. A team runs the same object store image on multiple laptops.

Compose configures a pinned MinIO image and persistent volume. See `docker-compose.yml`.

**Interview question.** Where do objects survive a restart?

In the named volume mounted at the server's data path.

## Structured logging

Writing logs as records with named fields. An operator filters all retry warnings by source.

CLI logging emits JSON with a timestamp, severity, source and operation. See `cli.py`, `engine.py`.

**Interview question.** What makes it easier to automate?

A machine can parse fields directly without guessing where the message places them.

## Data lineage

Information that connects an output with its origin. A report row links to its original purchase ID.

The event stores source, source record ID and times, and raw snapshots use the event ID. See `schema.py`, `storage.py`.

**Interview question.** How do I trace a Bronze event?

Use the source identity and event ID to locate the corresponding minimized snapshot when present.

## Persistent ingestion state

A record of previous work that survives restarts. A mail importer remembers messages it has processed.

SQLite stores source checkpoints, deduplication identities and pending batches. See `state.py`.

**Interview question.** Why persist checkpoint and data in order?

A checkpoint should advance only after the data it covers can be recovered.
