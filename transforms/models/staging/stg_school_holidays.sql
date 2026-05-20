with source as (
    select *
    from {{ source('dst_airlines', 'school_holidays') }}
),

renamed as (
    select
        description,
        start_date,
        end_date,
        location,
        zones,
        school_year,

        -- Calculate the duration of the holiday in days
        (end_date - start_date) as duration_days

    from source
)

select * from renamed