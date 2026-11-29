-- 01. Sentiment by configured topic
SELECT t.topic,p.label,count(*) FROM ai_predictions p CROSS JOIN LATERAL json_array_elements_text(p.body->'topics') AS t(topic) WHERE p.task='sentiment' GROUP BY 1,2 ORDER BY 1,2;

-- 02. Daily sentiment by model
SELECT date_trunc('day',event_time) AS day, model_id,label,count(*) FROM ai_predictions WHERE task='sentiment' GROUP BY 1,2,3;

-- 03. Sentiment by source
SELECT source,label,count(*) FROM ai_predictions WHERE task='sentiment' GROUP BY source,label;

-- 04. Emotion scores and counts
SELECT e.item->>'label' AS emotion,count(*),avg((e.item->>'score')::float) AS mean_score FROM ai_predictions p CROSS JOIN LATERAL json_array_elements(p.body->'output'->'items') AS e(item) WHERE p.task='emotions' GROUP BY 1 ORDER BY count(*) DESC;

-- 05. Entity frequencies
SELECT e.item->>'normalized' AS entity,e.item->>'type' AS kind,count(*) FROM ai_predictions p CROSS JOIN LATERAL json_array_elements(p.body->'output'->'items') AS e(item) WHERE p.task='entities' GROUP BY 1,2 ORDER BY count(*) DESC;

-- 06. Aspect sentiment
SELECT e.item->>'aspect' AS aspect,e.item->>'label' AS label,count(*) FROM ai_predictions p CROSS JOIN LATERAL json_array_elements(p.body->'output'->'items') AS e(item) WHERE p.task='aspects' GROUP BY 1,2;

-- 07. Negative sentiment momentum
WITH m AS (SELECT event_time::date AS day,model_id,count(*) FILTER(WHERE label='negative')::float/NULLIF(count(*),0) AS negative_share,count(*) AS n FROM ai_predictions WHERE task='sentiment' AND status IN ('ok','review') GROUP BY 1,2) SELECT *,negative_share-lag(negative_share) OVER(PARTITION BY model_id ORDER BY day) AS change FROM m WHERE n>=5;

-- 08. Configured topic growth
WITH counts AS (SELECT t.topic,p.event_time::date AS day,count(distinct p.event_id) AS n FROM ai_predictions p CROSS JOIN LATERAL json_array_elements_text(p.body->'topics') AS t(topic) GROUP BY 1,2) SELECT *,n-lag(n) OVER(PARTITION BY topic ORDER BY day) AS growth FROM counts;

-- 09. Keyword acceleration
WITH counts AS (SELECT e.item->>'keyword' AS word,p.event_time::date AS day,count(*) AS n FROM ai_predictions p CROSS JOIN LATERAL json_array_elements(p.body->'output'->'items') AS e(item) WHERE p.task='keywords' GROUP BY 1,2), d AS (SELECT *,n-lag(n) OVER(PARTITION BY word ORDER BY day) AS growth FROM counts) SELECT *,growth-lag(growth) OVER(PARTITION BY word ORDER BY day) AS acceleration FROM d;

-- 10. Sentiment model disagreements
SELECT event_id,count(distinct label) AS distinct_labels,count(*) AS predictions FROM ai_predictions WHERE task='sentiment' AND label IS NOT NULL GROUP BY event_id HAVING count(distinct label)>1;

-- 11. Review rate by model version
SELECT m.name,m.version,count(*) AS scored,avg(CASE WHEN p.status='review' THEN 1.0 ELSE 0.0 END) AS review_share FROM ai_predictions p JOIN ai_model_versions m ON p.model_id=m.id WHERE p.task='sentiment' GROUP BY 1,2;

-- 12. Prediction coverage by stage
SELECT task,count(distinct event_id) AS events,count(distinct event_id) FILTER(WHERE status='ok') AS ok_events FROM ai_predictions GROUP BY task;

-- 13. Stage latency percentiles
SELECT task,count(*),avg(duration_ms),percentile_cont(.95) WITHIN GROUP(ORDER BY duration_ms) AS p95 FROM ai_predictions GROUP BY task;

-- 14. Sentiment model label shares
SELECT model_id,label,count(*) AS n,count(*)::float/sum(count(*)) OVER(PARTITION BY model_id) AS share FROM ai_predictions WHERE task='sentiment' GROUP BY 1,2;

-- 15. Unavailable stage frequency
SELECT date_trunc('hour',inferred_at) AS hour,task,count(*) FROM ai_predictions WHERE status IN ('error','unavailable') GROUP BY 1,2;

-- 16. Feedback correction rates
SELECT p.task,count(*) AS feedback_count,count(*) FILTER(WHERE f.correction IS DISTINCT FROM p.label) AS changed FROM ai_feedback f JOIN ai_predictions p ON p.id=f.prediction_id GROUP BY p.task;

-- 17. Language coverage
SELECT language,count(distinct event_id) AS events FROM ai_predictions WHERE task='language' GROUP BY language;

-- 18. Prediction distribution across observed days
SELECT event_time::date AS day,label,count(*) AS n,count(*)::float/sum(count(*)) OVER(PARTITION BY event_time::date) AS proportion FROM ai_predictions WHERE task='sentiment' AND label IS NOT NULL GROUP BY 1,2;

-- 19. Pending publication batches
SELECT delivery_scope,count(*) FROM ai_batches WHERE published_at IS NULL GROUP BY delivery_scope;

-- 20. Latest prediction timestamps
SELECT source,task,max(inferred_at) AS latest FROM ai_predictions GROUP BY source,task;

-- 21. Positive-to-negative sentiment ratio
SELECT source,model_id,(count(*) FILTER(WHERE label='positive'))::float/NULLIF(count(*) FILTER(WHERE label='negative'),0) AS ratio FROM ai_predictions WHERE task='sentiment' GROUP BY 1,2;

-- 22. Source contribution without double counting models
WITH by_source AS (SELECT source,count(distinct event_id) AS n FROM ai_predictions GROUP BY source) SELECT *,n::float/sum(n) OVER() AS share FROM by_source;

-- 23. Embedding coverage and dimensionality
SELECT m.version,(p.body->'output'->>'dimension')::int AS dimension,count(*) FROM ai_predictions p JOIN ai_model_versions m ON p.model_id=m.id WHERE p.task='embedding' AND p.status IN ('ok','review') GROUP BY 1,2;

-- 24. Entity co-occurrence
WITH mentions AS (SELECT DISTINCT p.event_id,i.value->>'normalized' AS entity FROM ai_predictions p CROSS JOIN LATERAL json_array_elements(p.body->'output'->'items') i(value) WHERE p.task='entities') SELECT a.entity AS first,b.entity AS second,count(*) FROM mentions a JOIN mentions b ON a.event_id=b.event_id AND a.entity<b.entity GROUP BY 1,2 ORDER BY count(*) DESC;

-- 25. Confidence and review buckets
SELECT model_id,width_bucket(confidence,0,1.000001,10) AS bin,count(*),count(*) FILTER(WHERE status='review') AS review FROM ai_predictions WHERE confidence IS NOT NULL GROUP BY 1,2;

-- 26. Feedback recency
SELECT prediction_id,max(created_at) AS latest_review,count(*) AS corrections FROM ai_feedback GROUP BY prediction_id;

-- 27. Synthetic and live separation
SELECT body->>'is_synthetic' AS synthetic,count(DISTINCT event_id) FROM ai_predictions GROUP BY 1;

-- 28. Anomaly counts by analysis run
SELECT id,created_at,json_array_length(result->'alerts') AS alerts FROM ai_analysis_runs WHERE kind='anomalies' ORDER BY created_at DESC;

-- 29. Forecast backtest errors by method
SELECT r.created_at,m.key AS method,(m.value->>'mae')::float AS mae,(m.value->>'rmse')::float AS rmse
FROM ai_analysis_runs r CROSS JOIN LATERAL json_each(r.result->'methods') AS m(key,value)
WHERE r.kind='forecast' ORDER BY r.created_at DESC,m.key;

-- 30. Drift metrics by monitored field
SELECT r.created_at,m.key AS monitored,m.value->>'flag' AS flagged
FROM ai_analysis_runs r CROSS JOIN LATERAL json_each(r.result->'metrics') AS m(key,value)
WHERE r.kind='drift' ORDER BY r.created_at DESC,m.key;
