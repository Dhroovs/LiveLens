-- 01. Events by source
SELECT source, count(*) AS events FROM fact_events GROUP BY source ORDER BY events DESC;

-- 02. Events by topic
SELECT topic, count(*) AS events FROM bridge_event_topics GROUP BY topic ORDER BY events DESC;

-- 03. Hourly event volume
SELECT date_trunc('hour', event_time) AS hour, count(*) AS events FROM fact_events GROUP BY 1 ORDER BY 1;

-- 04. Daily event volume
SELECT d.day, count(e.event_id) AS events FROM dim_date d LEFT JOIN fact_events e ON e.event_day=d.day GROUP BY d.day ORDER BY d.day;

-- 05. Top topics in the most recent measured hour
SELECT b.topic, count(*) AS events FROM fact_events e JOIN bridge_event_topics b USING(event_id) WHERE e.event_time >= (SELECT max(event_time)-interval '1 hour' FROM fact_events) GROUP BY b.topic ORDER BY events DESC, b.topic LIMIT 10;

-- 06. Three-period rolling average
WITH t AS (SELECT event_day, count(*) AS n FROM fact_events GROUP BY event_day) SELECT event_day,n,avg(n) OVER (ORDER BY event_day ROWS BETWEEN 2 PRECEDING AND CURRENT ROW) AS rolling_average FROM t ORDER BY event_day;

-- 07. Source share of all arrivals stored
WITH t AS (SELECT source,count(*) AS n FROM fact_events GROUP BY source) SELECT source,n,round(100.0*n/sum(n) OVER (),2) AS percentage FROM t ORDER BY n DESC;

-- 08. Daily topic growth with LAG
WITH t AS (SELECT b.topic,e.event_day,count(*) AS n FROM fact_events e JOIN bridge_event_topics b USING(event_id) GROUP BY 1,2), l AS (SELECT *,lag(n) OVER (PARTITION BY topic ORDER BY event_day) AS previous FROM t) SELECT *,round(100.0*(n-previous)/NULLIF(previous,0),2) AS growth_pct FROM l ORDER BY topic,event_day;

-- 09. Check for duplicate source identities
SELECT source,source_record_id,count(*) AS copies FROM fact_events GROUP BY 1,2 HAVING count(*)>1;

-- 10. Missing publication time by source
SELECT source,count(*) AS events,count(*) FILTER (WHERE published_at IS NULL) AS missing_publication FROM fact_events GROUP BY source;

-- 11. Internal latency percentiles
SELECT source,round(avg(internal_latency_ms)::numeric,2) AS mean_ms,percentile_cont(0.95) WITHIN GROUP (ORDER BY internal_latency_ms) AS p95_ms FROM fact_events GROUP BY source;

-- 12. Publication-to-ingestion delay
SELECT source,avg(extract(epoch FROM (ingested_at-published_at))) AS mean_seconds FROM fact_events WHERE published_at IS NOT NULL GROUP BY source;

-- 13. Time since last ingestion
SELECT source,max(ingested_at) AS last_ingested, now()-max(ingested_at) AS freshness FROM fact_events GROUP BY source;

-- 14. Latest event using ROW_NUMBER
WITH ranked AS (SELECT event_id,source,title,event_time,row_number() OVER (PARTITION BY source ORDER BY event_time DESC,event_id) AS rn FROM fact_events) SELECT event_id,source,title,event_time FROM ranked WHERE rn=1;

-- 15. Topic rank with ties
WITH t AS (SELECT topic,count(*) AS n FROM bridge_event_topics GROUP BY topic) SELECT topic,n,rank() OVER (ORDER BY n DESC) AS rank,dense_rank() OVER (ORDER BY n DESC) AS dense_rank FROM t ORDER BY n DESC,topic;

-- 16. Gap to next observed day using LEAD
SELECT day,lead(day) OVER (ORDER BY day)-day AS days_to_next FROM dim_date ORDER BY day;

-- 17. Run reconciliation by outcome
SELECT run_id,status,count(*) AS arrivals FROM pipeline_receipts GROUP BY 1,2 ORDER BY 1,2;

-- 18. Pending and completed micro-batches
SELECT stream_id,count(*) FILTER (WHERE completed_at IS NULL) AS pending,count(*) FILTER (WHERE completed_at IS NOT NULL) AS completed FROM pipeline_processing_runs GROUP BY stream_id;

-- 19. Pipeline validation failures
SELECT category,count(*) AS failures FROM pipeline_error_events GROUP BY category ORDER BY failures DESC;

-- 20. Canonical event to topic relationships
SELECT e.event_id,e.source,e.title,coalesce(string_agg(b.topic,', ' ORDER BY b.topic),'') AS topics FROM fact_events e LEFT JOIN bridge_event_topics b USING(event_id) GROUP BY e.event_id ORDER BY e.event_id LIMIT 25;

-- 21. Tumbling and sliding counts
SELECT window_kind,dimension,label,window_start,window_end,event_count FROM fact_event_volume_windows ORDER BY window_start DESC,window_kind,label LIMIT 40;

-- 22. Topic coverage and unmatched events
SELECT count(*) AS events,count(*) FILTER (WHERE EXISTS (SELECT 1 FROM bridge_event_topics b WHERE b.event_id=e.event_id)) AS matched FROM fact_events e;

-- 23. Latency and storage time by batch
SELECT batch_id,input_count,accepted_count,rejected_count,warehouse_ms,silver_ms FROM pipeline_processing_runs ORDER BY completed_at DESC NULLS FIRST LIMIT 25;

-- 24. Kafka partition distribution
SELECT kafka_topic,kafka_partition,count(*) AS arrivals,min(kafka_offset) AS first_offset,max(kafka_offset) AS last_offset FROM pipeline_receipts GROUP BY 1,2 ORDER BY 1,2;

-- 25. Synthetic versus live facts
SELECT source,count(*) FILTER (WHERE is_synthetic) AS synthetic,count(*) FILTER (WHERE NOT is_synthetic) AS live FROM fact_events GROUP BY source;

-- 26. Unique accepted receipts without warehouse facts
SELECT r.event_id,r.kafka_topic,r.kafka_partition,r.kafka_offset FROM pipeline_receipts r LEFT JOIN fact_events f ON r.event_id=f.event_id WHERE r.status='accepted' AND f.event_id IS NULL;

-- 27. Topics monitored across sources
SELECT b.topic,count(DISTINCT f.source) AS sources,count(*) AS events FROM bridge_event_topics b JOIN fact_events f USING(event_id) GROUP BY b.topic HAVING count(*)>=2 ORDER BY sources DESC,events DESC;
