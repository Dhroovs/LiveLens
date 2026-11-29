-- Use in an isolated demo database. The planner toggles apply to this transaction only.
BEGIN;
SET LOCAL enable_indexscan = off;
SET LOCAL enable_bitmapscan = off;
SET LOCAL enable_indexonlyscan = off;
EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON)
SELECT event_id FROM fact_events ORDER BY event_id LIMIT 20;
SET LOCAL enable_indexscan = on;
SET LOCAL enable_bitmapscan = on;
SET LOCAL enable_indexonlyscan = on;
EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON)
SELECT event_id FROM fact_events ORDER BY event_id LIMIT 20;
ROLLBACK;
