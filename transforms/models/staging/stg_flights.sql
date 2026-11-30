with source as (
    select *
    from {{ source('dst_airlines', 'raw_flights') }}
),

renamed as (
    select
        id,
        flight_number,
        flight_schedule_date,
        haul,
        operational_suffix,
        service_type,
        scheduled_flight_duration,
        origin,
        destination,
        aircraft_type_code,
        aircraft_registration,
        aircraft_owner,
        scheduled_departure,
        actual_departure,
        actual_takeoff_time,
        departure_slot_time,
        target_off_block,
        estimated_takeoff_time,
        scheduled_arrival,
        actual_arrival,
        actual_touchdown_time,
        previous_flight_id,
        onward_flight_id,
        cancelled,
        delay_code,
        delay_duration,
        delay_reason_public,
        flight_status_public,
        leg_status_public,
        completion_percentage,

        -- Departure delay in minutes (handle PTxHyM, PTxH, PTyM, negative).
        -- An on-time flight comes as 'PT0S', so null means "unknown"
        -- (upcoming flight, missing data): keep it null, never 0.
        case
            when departure_delay is null then null
            else
                coalesce(
                    (regexp_match(departure_delay, 'PT(-?)([0-9]+)H'))[2]::int
                    * case when departure_delay like 'PT-%' then -60 else 60 end,
                    0
                )
                +
                coalesce(
                    (regexp_match(departure_delay, '([0-9]+)M'))[1]::int
                    * case when departure_delay like 'PT-%' then -1 else 1 end,
                    0
                )
        end as departure_delay_min,

        -- Arrival delay in minutes (same rule: null = unknown)
        case
            when arrival_delay is null then null
            else
                coalesce(
                    (regexp_match(arrival_delay, 'PT(-?)([0-9]+)H'))[2]::int
                    * case when arrival_delay like 'PT-%' then -60 else 60 end,
                    0
                )
                +
                coalesce(
                    (regexp_match(arrival_delay, '([0-9]+)M'))[1]::int
                    * case when arrival_delay like 'PT-%' then -1 else 1 end,
                    0
                )
        end as arrival_delay_min,

        -- Time features
        extract(hour from scheduled_departure)   as scheduled_hour,
        extract(dow from scheduled_departure)    as day_of_week,
        extract(month from flight_schedule_date) as month,
        extract(year from flight_schedule_date)  as year

    from source
),

final as (
    select
        *,
        case
            when departure_delay_min is null then null  -- unknown, not "on time"
            when departure_delay_min >= 15 then 1
            else 0
        end as is_delayed
    from renamed
)

select * from final