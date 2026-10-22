with source as (
    select *
    from {{ source('dst_airlines', 'raw_weather_forecast') }}
),

renamed as (
    select
        time,
        station_id,
        fetched_at,
        temp,
        dwpt,
        rhum,
        prcp,
        wdir,
        wspd,
        wpgt,
        pres,
        coco,

        -- Time features
        extract(hour from time)    as hour,
        extract(dow from time)     as day_of_week,
        extract(month from time)   as month,
        extract(year from time)    as year,

        -- Weather conditions (same rules as stg_weather, so forecast and
        -- observed weather produce identical flags for the model)
        case when coco in (14, 15, 16, 21, 22) then 1 else 0 end as is_snow,
        case when coco in (5, 6) then 1 else 0 end               as is_fog,
        case when coco in (25, 26, 27) then 1 else 0 end         as is_storm,
        case when wspd > 50 then 1 else 0 end                    as is_strong_wind,
        case when prcp > 5 then 1 else 0 end                     as is_heavy_rain

    from source
)

select * from renamed
