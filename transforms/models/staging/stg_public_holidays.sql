with source as (
    select *
    from {{ source('dst_airlines', 'public_holidays') }}
),

renamed as (
    select
        date,
        nom,
        is_holiday,

        -- Day of week, where 0 is Sunday and 6 is Saturday
        extract(dow from date) as day_of_week

    from source
)

select * from renamed