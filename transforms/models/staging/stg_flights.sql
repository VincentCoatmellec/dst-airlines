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

        -- Departure delay in minutes (negative if early, positive if late)
        case
            when departure_delay ~ '^PT-?[0-9]+M$'
            then cast(
                regexp_replace(departure_delay, 'PT(-?)([0-9]+)M', '\1\2')
                as integer
            )
            else 0
        end as departure_delay_min,

        -- Arrival delay in minutes (negative if early, positive if late)
        case
            when arrival_delay ~ '^PT-?[0-9]+M$'
            then cast(
                regexp_replace(arrival_delay, 'PT(-?)([0-9]+)M', '\1\2')
                as integer
            )
            else 0
        end as arrival_delay_min,

        -- Time features
        extract(hour from scheduled_departure)   as scheduled_hour,
        extract(dow from scheduled_departure)    as day_of_week,
        extract(month from flight_schedule_date) as month,
        extract(year from flight_schedule_date)  as year,

        -- Binary target variable: 1 if departure delay >= 15 minutes, else 0
        case
            when departure_delay ~ '^PT-?[0-9]+M$'
            and cast(
                regexp_replace(departure_delay, 'PT(-?)([0-9]+)M', '\1\2')
                as integer
            ) >= 15
            then 1
            else 0
        end as is_delayed

    from source
)

select * from renamed