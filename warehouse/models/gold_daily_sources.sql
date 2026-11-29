select
    md5(event_day::text || '|' || source) as grain_id,
    event_day as day,
    source,
    count(*) as event_count,
    count(*) filter (where is_synthetic) as synthetic_count
from {{ source('silver', 'fact_events') }}
group by event_day, source
