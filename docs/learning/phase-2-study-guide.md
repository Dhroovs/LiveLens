# Phase 2 study guide

Module basenames refer to `src/livelens/streaming/` unless another path is shown.

## Batch and streaming processing

Batch works on a bounded collection and streaming processes arrivals incrementally. A daily sales report versus a continuously updating ticket counter. Choose streaming when freshness matters and batch when reprocessing a bounded history.

Spark micro-batches consume Kafka. Replay reads bounded Bronze files. See `spark.py`, `replay.py`.

**Interview question.** When is a nightly batch sufficient?

When the dataset and consumers can tolerate waiting until the next scheduled run.

## Distributed systems

Components coordinate across processes and machines. A restaurant coordinates orders between a counter, kitchen and delivery team. Each component can fail separately, so recovery and ownership matter.

Ingestion, Kafka, Spark and PostgreSQL have distinct persistence boundaries. See `docker-compose.yml`, `streaming-architecture.md`.

**Interview question.** Why can timeout outcomes be ambiguous?

The receiver may have finished even though the sender did not receive a response.

## Event-driven architecture

A producer records a state change and consumers react independently. A parcel scan updates tracking and triggers notifications. It decouples producers and consumers through a stable contract.

The core and future inference consume separate Kafka streams. See `kafka.py`, `spark.py`.

**Interview question.** Why use a broker between ingestion and processing?

It buffers work and lets consumers operate independently of source polling.

## Apache Kafka

A durable distributed log for event streams. A numbered append-only journal. Retention and offsets support decoupling, restart and replay.

The KRaft broker stores namespaced raw, validated and recovery topics. See `kafka.py`, `docker-compose.yml`.

**Interview question.** Is Kafka the archive of record here?

The Bronze files are the long-lived archive. Kafka retains a bounded recent history.

## Kafka brokers

Server processes that store and serve topic partitions. A librarian handles requests for multiple shelves. Broker health and replication affect availability.

The development configuration runs one combined broker and controller. See `docker-compose.yml`.

**Interview question.** What happens when the sole broker goes down?

Producers cannot acknowledge delivery and consumers wait until the broker recovers.

## Kafka topics

Named categories containing append-only logs. Separate inboxes for incoming, processed and failed records. They define who reads each stream and what payload to expect.

Raw, validated, DLQ, metrics and replay topics have explicit names. See `kafka.py`.

**Interview question.** Why introduce a dedicated replay topic?

It keeps historical inputs separate until a replay query is explicitly started.

## Kafka partitions

Independent log shards inside one topic. Several checkout lanes with their own queues. Partitions increase concurrency and limit ordering scope.

The default has three partitions. Event IDs are assigned with compatible Murmur2 hashing. See `kafka.py`.

**Interview question.** Can two partitions have the same offset?

Yes. Topic, partition and offset together identify physical lineage.

## Kafka offsets

Positions in an individual partition. Numbered entries in one ledger. They locate progress and support selective replay.

Spark checkpoints offsets and the warehouse records physical message receipts. See `spark.py`, `database.py`.

**Interview question.** What does a committed offset usually mean?

It is the next position the group should resume from for that partition.

## Kafka producers

Clients that send records to a broker. A sender submits a registered letter. The sender must decide whether delivery is confirmed.

The publisher waits for callbacks and flushes within a deadline. See `kafka.py`.

**Interview question.** When can LiveLens clear a pending producer batch?

After its archive files are written and Kafka confirms all staged publications.

## Kafka consumers

Clients that read from topic partitions. A reader bookmarks log pages. A consumer needs correct position and processing behavior on restart.

The diagnostic client allows manual commits. Spark owns its separate checkpoint. See `commands.py`, `spark.py`.

**Interview question.** Why commit after handling an item?

A crash before handling otherwise skips that item on restart.

## Consumer groups

Consumers coordinate to share a stream workload. Three workers split one queue while another team reads its own copy. Groups balance work and maintain separate offsets.

The inspection CLI accepts group names and displays partition assignments. See `commands.py`.

**Interview question.** What if four group members share three partitions?

At least one member has no partition for that topic.

## KRaft

Kafka's built-in metadata consensus. A controller quorum agrees on partition assignments. It removes the separate ZooKeeper dependency.

The local broker runs combined controller and broker roles. See `docker-compose.yml`.

**Interview question.** Why use a dedicated controller quorum in production?

Multiple controllers tolerate failures and isolate metadata work.

## Replication

Maintaining broker copies of a partition. A mirrored journal kept on several servers. Replicas protect against a broker failure if enough are live.

The local stack uses one replica because it has one broker. See `docker-compose.yml`.

**Interview question.** Does acks all create replicas?

It waits for the configured acknowledgement condition. Replica count is a separate setting.

## Retention

Rules that expire storage by age or size. Keep recent dispatch logs for three days. A lagging consumer can lose access to expired offsets.

Broker retention defaults to 72 hours and Bronze is used for older recovery. See `kafka.py`, `configs/streaming.yaml`.

**Interview question.** How can you recover beyond retention?

Choose an isolated replay run sourced from the Bronze archive.

## Producer acknowledgements

Broker confirmation that a publish met its durability settings. A signed receipt for a delivery. The producer should retain pending work until confirmation.

The Kafka publisher uses acks all, callbacks and a flush deadline. See `kafka.py`.

**Interview question.** Is enqueueing a record a broker acknowledgement?

No. The delivery callback confirms the acknowledgement or reports failure.

## Message ordering

The sequence in which records appear in a log. Each checkout line has a consistent order. Kafka ordering is per partition.

Stable event keys keep one identity in its partition within a fixed partition layout. See `kafka.py`.

**Interview question.** Do Kafka offsets order all events globally?

No. Compare event timestamps or sequences explicitly across partitions.

## Delivery guarantees

A description of loss and repeat behavior around failures. A delivery policy explains whether repeated parcels are possible. Clear guarantees determine recovery and sink design.

LiveLens documents at-least-once delivery with idempotent fact and file writes. See `engine.py`, `database.py`, `silver.py`.

**Interview question.** Where can message repetitions still occur?

After a crash between broker acknowledgement and durable completion in another system.

## At-most-once processing

Each item is attempted no more than once, with possible loss. A task is crossed off before a worker starts it. It may favor speed where dropping occasional data is acceptable.

The diagnostic tool illustrates commitment timing and defaults to no commit. See `commands.py`.

**Interview question.** How would commit-before-processing become at most once?

A crash after committing skips unfinished processing on resume.

## At-least-once processing

Items can be attempted again after a failure. An unacknowledged task re-enters a queue. It reduces loss but requires duplicate-safe outputs.

Spark checkpoints after the batch callback completes. Retried batches use the same identity. See `spark.py`, `database.py`.

**Interview question.** Why can consumer retries produce duplicates?

A crash can occur after a write and before the offset or completion boundary.

## Exactly-once semantics

A defined operation has one observable effect despite retries. A transfer carries a unique invoice ID with one ledger effect. Guarantees are scoped to a system and failure model.

Facts and file keys are idempotent. PostgreSQL, files and Kafka have no shared transaction. See `database.py`, `silver.py`.

**Interview question.** Does an idempotent Kafka producer make the entire stream exactly once?

No. It addresses producer retransmission while independent sinks retain their own boundaries.

## Idempotency

Repeating an operation leaves the same intended final state. Saving the same document version at the same key. It enables recovery with durable retries.

Stable IDs, database conflicts and deterministic file names protect outputs. See `database.py`, `silver.py`.

**Interview question.** Why key files by batch?

The same interrupted batch can finish without creating a second set of artifact names.

## Consumer lag

The gap between a readable end offset and a consumer position. How many pages remain in a journal. Growing backlog can expose capacity or availability issues.

The CLI queries ordinary group offsets. Spark progress tracks its own source offsets. See `kafka.py`, `spark.py`.

**Interview question.** Why can ordinary group lag mislead for Spark?

Spark Structured Streaming manages its offsets using checkpoints.

## Backpressure

Limiting input to match processing capacity. A gate meters arrivals to an overwhelmed counter. It prevents overload and gives operators useful bounds.

Spark caps offsets per trigger and the producer uses bounded queue waits. See `configs/streaming.yaml`, `spark.py`, `kafka.py`.

**Interview question.** What if arrivals exceed capacity for hours?

Kafka backlog grows and may eventually exceed retention. Scale or reduce the workload.

## Apache Spark

A distributed compute framework. A coordinator assigns work to multiple workers. It scales transformations and stateful processing.

LiveLens runs Structured Streaming with a resource-conscious local master. See `spark.py`.

**Interview question.** Does local mode prove cluster-scale throughput?

It verifies semantics and developer behavior on one machine only.

## PySpark

Python APIs that drive Spark's engine. A Python control panel delegates work to Spark. Native expressions can execute in Spark instead of Python per row.

The core uses native JSON projection and a bounded Python callback. See `spark.py`.

**Interview question.** What is the cost of per-row Python UDFs?

They can add serialization and prevent some optimizer improvements.

## Spark drivers and executors

The driver plans jobs and executors run tasks. A supervisor delegates work to workers. Large driver collections can exhaust memory.

The local driver iterates a capped micro-batch and submits bounded database inserts. See `spark.py`, `database.py`.

**Interview question.** Why are data sizes capped before driver-side writes?

Only a bounded batch should cross the driver boundary for transactional database work.

## Spark DataFrames

Schema-aware datasets represented as columns. A typed spreadsheet that can be split across workers. Explicit schemas expose types to the optimizer.

Kafka JSON and the validated window input use declared Spark schemas. See `spark.py`.

**Interview question.** Why declare the JSON schema explicitly?

Streaming needs predictable types and parse behavior for every micro-batch.

## Lazy evaluation

Spark builds plans before executing them. A recipe is written before cooking starts. It lets Spark optimize a series of operations together.

Selects and projections become work when a streaming query starts or a callback runs an action. See `spark.py`.

**Interview question.** Does withColumn immediately rewrite every row?

It adds an expression to the plan for later execution.

## Transformations and actions

Transformations build plans and actions request results. Designing an assembly line versus switching it on. Unnecessary actions can repeat work.

The core projects columns before bounded iteration materializes rows. See `spark.py`.

**Interview question.** Is toLocalIterator an action?

Yes. It asks Spark to deliver result rows to the driver.

## Structured Streaming

Spark's incremental DataFrame computation engine. A continually updated count for new orders. It supports checkpoints, event time and state.

Spark reads Kafka and runs independent core and window queries. See `spark.py`.

**Interview question.** Why keep stateful window queries separate from core?

Each stateful query has its own offsets, checkpoint and state lifecycle.

## Micro-batch processing

Process arriving records in small bounded batches. A courier sorts deliveries every few seconds. It amortizes overhead while introducing trigger latency.

The default trigger is five seconds with a capped offset count. See `configs/streaming.yaml`, `spark.py`.

**Interview question.** What drives latency even with low traffic?

Waiting for the trigger and query scheduling can dominate the time.

## Event time

When an event actually occurred at its source. When a ticket was opened. It lets late arrivals count in the correct period.

Publication is preferred, with ingestion as the fallback. See `spark.py`.

**Interview question.** Why keep both publication and ingestion?

They measure occurrence and arrival separately and reveal delays.

## Processing time

When the pipeline handles an event. When an analyst receives the ticket. It measures internal latency and runtime activity.

The job records the Spark batch start and separately measures warehouse and Silver time. See `spark.py`.

**Interview question.** Is event-time delay the same as processing latency?

No. Old source events can be processed quickly after recent broker arrival.

## Watermarking

An event-time progress boundary used to discard old state. Close a time bucket after waiting for late delivery. It balances late-arrival completeness against state size.

Three window queries use a configurable event-time watermark. See `spark.py`, `configs/streaming.yaml`.

**Interview question.** Can a record beyond the watermark still be stored?

Yes. Core Silver and warehouse writes are independent of the window aggregation.

## Tumbling windows

Fixed, adjacent intervals that never overlap. Independent per-minute scoreboard totals. They support period-over-period counts.

LiveLens has one-minute and five-minute tumbling queries. See `spark.py`.

**Interview question.** What happens at exactly 12:01:00 UTC?

The record belongs to the next one-minute interval because the end is exclusive.

## Sliding windows

Overlapping time windows with a fixed step. A five-minute moving count recalculated each minute. They smooth trends while storing overlapping state.

The sliding query uses size five minutes and slide one minute. See `spark.py`.

**Interview question.** Can one record count in multiple windows?

Yes. It belongs to each active interval that contains its timestamp.

## Stateful processing

A query needs retained information from earlier inputs. A scoreboard remembers previously counted tickets. It requires appropriately bounded state and recovery.

Window queries maintain sets of event IDs until the state becomes old enough to evict. See `spark.py`.

**Interview question.** What trade-off does collect_set make?

It suppresses repeated IDs inside a window while consuming memory per distinct ID.

## Checkpointing

Persist a query's progress and any recoverable state. Save a bookmark and scoreboard after each finished round. It lets a query restart without arbitrary offset resets.

Each named query has its own persistent directory and stable batch identity. See `spark.py`.

**Interview question.** Why avoid reusing a checkpoint after changing state schema?

The new query may not understand the earlier saved state or offsets.

## Dead Letter Queues

Capture records excluded by permanent processing errors. Damaged packages go to an inspection bin. Bad input can be investigated without stopping the healthy stream.

DLQ includes Kafka coordinates, reason, stage and bounded correction attempts. See `spark.py`, `replay.py`.

**Interview question.** Should a transient PostgreSQL timeout go to DLQ?

No. Retry the batch so healthy records are not incorrectly classified as invalid.

## Event replay

Re-read past events into a chosen processing context. Play a recorded match from the beginning. It enables repair, testing and downstream rebuilds.

Bronze JSONL, Parquet and retained Kafka can feed an isolated topic. See `replay.py`.

**Interview question.** What stays stable on replay?

Event IDs and source timestamps stay the same. The replay run and new Kafka offsets are separate.

## Data lineage

Trace a row to its origin and processing coordinates. A package label links purchase, shipment and delivery. It helps debug gaps and answer provenance questions.

Lineage looks up source identity, broker coordinates, receipt and Silver batch key. See `commands.py`, `database.py`.

**Interview question.** How do you trace a validated record to Kafka?

Start with its event ID and read topic, partition and offset from its receipt.

## Data reconciliation

Account for results across pipeline stages. Match dispatch receipts with warehouse inventory. It detects missing outputs even when a service reports success.

The CLI compares run receipts with unique facts, Silver files and batch completion. See `silver.py`.

**Interview question.** Should intentional duplicates count as missing?

No. Their separate outcome explains why they have no new fact row.

## Medallion architecture

Organize artifacts by processing and trust level. A sorting line separates incoming, cleaned and summarized goods. Layering preserves provenance and enables recovery.

Phase 1 Bronze is archived input and Phase 2 Silver is normalized validated data. See `storage.py`, `silver.py`.

**Interview question.** Where would aggregate business metrics belong?

Gold is the planned curated layer. The Phase 2 window table supports operational analysis.

## Silver data layer

A standardized dataset after validation and cleaning. Normalize submitted forms into consistent fields. It supports downstream analytics and enrichment.

Typed Parquet carries canonical identity, normalized text, dates and lineage. See `silver.py`.

**Interview question.** Why still preserve the canonical event?

The archive and nested Kafka contract retain source semantics for auditing and replay.

## PostgreSQL

A relational database with constraints and transactional SQL. A warehouse register links products and orders. Serving queries need consistent joins and duplicate protection.

Facts, topic bridges, receipts and windows are transactional tables. See `database.py`, `migrations/versions/0001_phase2.py`.

**Interview question.** When might you choose a larger warehouse?

When scan volume, retention or analytical concurrency outgrows a single relational server.

## Data warehousing

Model data for querying trends and relationships. Organize order facts by customer and date. Good grain and keys avoid double counting.

The Phase 2 warehouse separates events, dates, sources and topic relationships. See `database-schema.md`.

**Interview question.** What does fact grain mean?

It defines what one row represents before you group or join it.

## Fact tables

Tables that describe recorded observations and measures. A sales table records one order line per row. Clear grain determines valid aggregations.

fact_events has one row per accepted event ID. Window facts have one row per window/dimension. See `database.py`.

**Interview question.** Why are duplicate arrivals saved to receipts instead?

The transport observed multiple physical arrivals for a single fact.

## Dimension tables

Entities used to group and interpret facts. A shop groups sales by store or category. Dimensions provide consistent labels and relationships.

Sources, topics and UTC event dates have individual dimension tables. See `database.py`.

**Interview question.** Why use a topic bridge?

An event can match multiple topics while maintaining one event fact.

## Star schemas

Facts joined to related dimensions for analytics. An event table at the center connects to source, date and topic. This makes grouping and common joins straightforward.

The model uses source/date dimensions and a bridge to the many-to-many topic dimension. See `database-schema.md`.

**Interview question.** Does every fact need the same dimensions?

No. Choose dimensions according to its defined grain and queries.

## Database indexes

Structures that help locate, join or order rows. An index in a book locates subjects without reading every page. They trade storage and write cost for selectivity or ordering.

The model indexes event times, sources, receipts and reverse topic lookups. See `database.py`.

**Interview question.** When is a sequential scan appropriate?

When most rows are needed or the relation is small enough that access overhead dominates.

## Query execution plans

The operations PostgreSQL chooses for SQL. A route map showing each transfer point. Plans explain scans, sorts and actual performance.

The isolated experiment uses EXPLAIN ANALYZE before and after adding a temporary index. See `scripts/phase2_query_plan.py`.

**Interview question.** What does ANALYZE add to EXPLAIN?

It executes the query and includes observed rows and timing.

## Database transactions

A group of changes commits or rolls back together. An order and its line items succeed together. They preserve consistency under errors.

Dimensions, facts, receipts and batch claims use one bounded transaction. See `database.py`.

**Interview question.** Does PostgreSQL's transaction include Parquet?

No. File and broker writes follow separate retry boundaries.

## Database upserts

Insert a row or apply a policy when its key already exists. A contact book checks whether an ID is already present. It makes repeated writes predictable.

Facts retain first-seen data and windows replace counts by natural key. See `database.py`.

**Interview question.** Why avoid incrementing a window total on batch retry?

A repeated update could add the same arrivals twice. Store the current computed total.

## Schema migrations

Versioned changes to a database schema. A builder follows ordered renovations. Migration history makes environments reproducible.

Alembic applies the frozen baseline revision before Spark starts against the warehouse. See `migrations/env.py`, `migrations/versions/0001_phase2.py`.

**Interview question.** Why freeze the revision independently of current metadata?

An old revision should create the same original schema even after later models change.
