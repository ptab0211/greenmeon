with

warmth as (

    select * from {{ ref('int_maize__daily_warmth') }}

),

weather as (

    select * from {{ ref('stg_weather_open_meteo__daily') }}

),

aflatoxin as (

    select * from {{ ref('aflatoxin_trader_series') }}

),

silking as (

    select
        location_name,
        harvest_year,
        min(weather_date) as silking_date
    from warmth
    where gdd_since_sowing >= 780
    group by location_name, harvest_year

),

stress as (

    select
        silking.location_name,
        silking.harvest_year,
        silking.silking_date,
        count(*) filter (where weather.tmax_c >= 32) as hot_days,
        sum(weather.rain_mm) as rain_mm
    from silking
    inner join weather
        on silking.location_name = weather.location_name
        and weather.weather_date >= silking.silking_date
        and weather.weather_date < silking.silking_date + interval 60 day
    group by silking.location_name, silking.harvest_year, silking.silking_date

)

select
    stress.location_name,
    stress.harvest_year,
    stress.silking_date,
    stress.hot_days,
    stress.rain_mm,
    aflatoxin.samples as aflatoxin_samples,
    aflatoxin.samples_above_30_ug_kg / aflatoxin.samples as aflatoxin_share_above_30
from stress
left join aflatoxin
    on stress.harvest_year = aflatoxin.harvest_year
