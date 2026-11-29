# Phase 2 SQL practice

In the verified development run, queries 9 and 26 returned zero rows. No source identity had duplicate facts, and every accepted receipt had a warehouse fact. The live-source reconciliation counted two Hacker News facts and 40 RSS facts.

Run `livelens database sql --query 14` and change the number to practice each query on a migrated PostgreSQL instance. Pass `--limit` to bound returned examples. The [query catalogue](../../sql/analytics/queries.sql) contains the statements. The [index experiment](../../scripts/phase2_query_plan.py) uses a private temporary table and compares plans before and after creating an index.

## 1. Events by source

Group facts by source. Each fact contributes exactly once.

## 2. Events by topic

Count the topic bridge. An event can appear in several topic groups.

## 3. Hourly event volume

Bucket standardized event time into hours using PostgreSQL date_trunc.

## 4. Daily event volume

Join date dimensions with facts to count rows by UTC calendar day.

## 5. Top topics in the most recent measured hour

Use the newest measured event as the anchor, which works for historical data.

## 6. Three-period rolling average

Compute a three-row moving average over daily totals. Missing calendar days require a calendar series if zero days should count.

## 7. Source share of all arrivals stored

Divide each source count by a window sum across all sources.

## 8. Daily topic growth with LAG

Compare each topic's current daily count to its preceding observed day. NULLIF guards division by zero.

## 9. Check for duplicate source identities

Group by natural source identity and look for multiple facts. The unique constraint should keep this empty.

## 10. Missing publication time by source

Use FILTER to count missing publication timestamps alongside total rows.

## 11. Internal latency percentiles

Compute continuous P95 and average broker-to-processing delay by source.

## 12. Publication-to-ingestion delay

Subtract publication time from ingestion time. This measures source delay and can be large for replay or synthetic fixtures.

## 13. Time since last ingestion

Check the latest ingestion time and compare with the database clock.

## 14. Latest event using ROW_NUMBER

Assign row numbers within each source to retrieve its single latest event deterministically.

## 15. Topic rank with ties

Compare RANK and DENSE_RANK to see the different handling of gaps after equal values.

## 16. Gap to next observed day using LEAD

Use LEAD to measure gaps in observed calendar dimensions.

## 17. Run reconciliation by outcome

Group receipt outcomes by run to account for physical Kafka messages.

## 18. Pending and completed micro-batches

Check whether the batch callback completed its external sink work.

## 19. Pipeline validation failures

Count rejected records by the cause persisted in the database.

## 20. Canonical event to topic relationships

Aggregate matched topic labels while preserving events with no topic relationship.

## 21. Tumbling and sliding counts

Inspect the three Spark time-window variants and their source/topic labels.

## 22. Topic coverage and unmatched events

Use conditional aggregation to validate how many accepted events had any topic.

## 23. Latency and storage time by batch

Compare warehouse and Silver time for completed batches and inspect outstanding work.

## 24. Kafka partition distribution

See data skew and offsets per physical partition. Offsets can have gaps.

## 25. Synthetic versus live facts

Distinguish fixture data from live data with the explicit synthetic flag.

## 26. Unique accepted receipts without warehouse facts

Find accepted receipts lacking a corresponding warehouse event. The result should be empty.

## 27. Topics monitored across sources

Compare topic spread across sources and exclude topics represented by only one event.
