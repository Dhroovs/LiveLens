select cast(sum(event_count) as bigint) from {{ ref('gold_daily_sources') }}
having coalesce(sum(event_count), 0) != (select count(*) from {{ source('silver', 'fact_events') }})
