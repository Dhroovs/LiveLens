with memberships as (
    select e.event_day, e.source, coalesce(t.topic, 'unclassified') as topic
    from {{ source('silver', 'fact_events') }} e
    left join {{ source('silver', 'bridge_event_topics') }} t on t.event_id = e.event_id
)
select
    md5(event_day::text || '|' || source || '|' || topic) as grain_id,
    event_day as day, source, topic, count(*) as event_count
from memberships
group by event_day, source, topic
