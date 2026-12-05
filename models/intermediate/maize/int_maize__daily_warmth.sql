with

weather as (

    select * from {{ ref('stg_weather_open_meteo__daily') }}

),

warmth as (

    select
        location_name,
        year(weather_date) as harvest_year,
        weather_date,
        (least(greatest(tmin_c, 10), 30) + least(greatest(tmax_c, 10), 30)) / 2 - 10 as gdd
    from weather
    where weather_date >= make_date(year(weather_date), 4, 20)

)

select
    location_name,
    harvest_year,
    weather_date,
    gdd,
    sum(gdd) over (
        partition by location_name, harvest_year
        order by weather_date
    ) as gdd_since_sowing
from warmth
