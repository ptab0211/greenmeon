with files as (

    select
        _metadata.file_path as file_path,
        latitude,
        longitude,
        daily
    from read_files(
        '/Volumes/greenmelon/raw/files/weather_open_meteo',
        format => 'json'
    )

),

days as (

    select
        regexp_extract(file_path, '([^/]+)\\.json$', 1) as location_name,
        latitude,
        longitude,
        to_date(regexp_extract(file_path, 'fetch_date=([0-9-]+)', 1)) as fetch_date,
        to_date(day_time) as weather_date,
        daily.temperature_2m_max[idx] as tmax_c,
        daily.temperature_2m_min[idx] as tmin_c,
        daily.precipitation_sum[idx] as rain_mm
    from files
    lateral view posexplode(daily.time) t as idx, day_time

)

select
    location_name,
    latitude,
    longitude,
    weather_date,
    tmax_c,
    tmin_c,
    rain_mm,
    fetch_date
from days
qualify row_number() over (
    partition by location_name, weather_date
    order by fetch_date desc
) = 1
