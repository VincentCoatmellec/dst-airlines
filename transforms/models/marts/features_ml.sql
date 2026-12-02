with flights as (
    select * from {{ ref('stg_flights') }}
    where destination in ('LHR', 'NCE', 'LIS')
),

all_flights as (
    select * from {{ ref('stg_flights') }}
),

observed_weather as (
    select * from {{ ref('stg_weather') }}
),

forecast_weather as (
    select * from {{ ref('stg_weather_forecast') }}
),

-- One row per hour: the observed weather when it exists, otherwise the
-- forecast (hours that haven't happened yet, i.e. upcoming flights).
-- Whole rows, never a mix of observed and forecast columns for one hour.
weather as (
    select
        time, temp, rhum, prcp, wspd, wpgt, pres, coco,
        is_snow, is_fog, is_storm, is_strong_wind, is_heavy_rain,
        'observed' as weather_source
    from observed_weather

    union all

    select
        time, temp, rhum, prcp, wspd, wpgt, pres, coco,
        is_snow, is_fog, is_storm, is_strong_wind, is_heavy_rain,
        'forecast' as weather_source
    from forecast_weather fw
    where not exists (
        select 1 from observed_weather ow where ow.time = fw.time
    )
),

public_holidays as (
    select * from {{ ref('stg_public_holidays') }}
),

school_holidays as (
    select * from {{ ref('stg_school_holidays') }}
),

events as (
    select * from {{ ref('stg_events') }}
),

final as (
    select
        -- Identifiers
        f.id,
        f.flight_number,
        f.flight_schedule_date,
        f.haul,
        f.origin,
        f.destination,
        f.aircraft_type_code,
        f.aircraft_registration,
        f.service_type,

        -- Time features
        f.scheduled_departure,
        f.scheduled_hour,
        f.day_of_week,
        f.month,
        f.year,

        -- Previous rotation
        f.previous_flight_id,
        coalesce(prev_f.departure_delay_min, 0) as previous_flight_delay_min,
        case when prev_f.id is not null then 1 else 0 end as previous_flight_known,

        -- Weather at departure time ('observed' / 'forecast' / null if
        -- none: for checking only, not a model feature)
        w.weather_source,
        w.temp,
        w.rhum,
        w.prcp,
        w.wspd,
        w.wpgt,
        w.pres,
        w.coco,
        w.is_snow,
        w.is_fog,
        w.is_storm,
        w.is_strong_wind,
        w.is_heavy_rain,

        -- Public holidays
        case when ph.date is not null then 1 else 0 end as is_public_holiday,
        ph.nom as public_holiday_name,

        -- School holidays
        case when sh.description is not null then 1 else 0 end as is_school_holiday,
        sh.description as school_holiday_name,
        -- 0 outside holidays: left null, the model would fill it with the
        -- median duration and treat a regular day as a 16-day holiday.
        coalesce(sh.duration_days, 0) as school_holiday_duration,

        -- Contextual disruption events (news articles matching destination/date)
        case when ev.event_date is not null then 1 else 0 end as has_disruption_event,

        -- Targets. Null = nothing to learn from: upcoming flight (no
        -- outcome yet), missing delay, or cancelled flight (a delay means
        -- nothing for a flight that didn't fly). Training drops these rows;
        -- they stay here so upcoming flights can still be scored.
        case when f.cancelled = 'Y' then null else f.departure_delay_min end as departure_delay_min,
        case when f.cancelled = 'Y' then null else f.is_delayed end as is_delayed

    from flights f

    -- Weather join on scheduled departure hour
    left join weather w
        on date_trunc('hour', f.scheduled_departure) = w.time

    -- Public holidays join on flight schedule date
    left join public_holidays ph
        on f.flight_schedule_date = ph.date

    -- School holidays join on flight schedule date falling within holiday period
    left join school_holidays sh
        on f.flight_schedule_date between sh.start_date and sh.end_date

    -- Previous flight join to get previous flight delay
    left join all_flights prev_f
        on f.previous_flight_id = prev_f.id

    -- Disruption events join on destination + flight schedule date.
    -- stg_events is pre-aggregated to one row per (destination, event_date),
    -- so this join can never duplicate a flight row.
    left join events ev
        on f.destination = ev.destination
        and f.flight_schedule_date = ev.event_date
)

select * from final
order by flight_schedule_date desc