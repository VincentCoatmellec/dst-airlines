with source as (
    select *
    from {{ source('dst_airlines', 'raw_events') }}
),

-- Deduplicated by (destination, event_date): several raw articles can share
-- the same destination/date (different keywords, different sources), and
-- joining raw_events directly into features_ml on that key would duplicate
-- flight rows once per matching article. "distinct" first guarantees at
-- most one row per (destination, event_date), safe to join 1:1 with a flight.
aggregated as (
    select distinct
        destination,
        event_date

    from source
    where event_date is not null
)

select * from aggregated
