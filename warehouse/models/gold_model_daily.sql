with predictions as (
    select (inferred_at at time zone 'UTC')::date as day, model_id, task, status, duration_ms
    from {{ source('silver', 'ai_predictions') }}
    where inferred_at is not null
)
select
    md5(day::text || '|' || model_id || '|' || task || '|' || status) as grain_id,
    day, model_id, task, status, count(*) as prediction_count,
    avg(duration_ms) as mean_inference_ms
from predictions
group by day, model_id, task, status
