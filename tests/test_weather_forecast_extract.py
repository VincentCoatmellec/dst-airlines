from src.extract.weather_forecast import WeatherForecastExtractor


def fake_hourly(**overrides) -> dict:
    """ Builds a one-hour Open-Meteo "hourly" block, with optional overrides.

    Returns:
        dict: Column-oriented hourly payload, as returned by Open-Meteo.
    """
    hourly = {
        "time": ["2026-10-22T10:00"],
        "temperature_2m": [9.3],
        "dew_point_2m": [4.5],
        "relative_humidity_2m": [72],
        "precipitation": [0.4],
        "wind_direction_10m": [223],
        "wind_speed_10m": [12.7],
        "wind_gusts_10m": [29.9],
        "pressure_msl": [1017.2],
        "weather_code": [63],
    }
    hourly.update(overrides)
    return hourly


def test_parse_hourly_uses_raw_weather_column_names():
    records = WeatherForecastExtractor()._parse_hourly(fake_hourly())

    assert records == [{
        "time": "2026-10-22T10:00",
        "temp": 9.3,
        "dwpt": 4.5,
        "rhum": 72,
        "prcp": 0.4,
        "wdir": 223,
        "wspd": 12.7,
        "wpgt": 29.9,
        "pres": 1017.2,
        "coco": 8,
    }]


def test_parse_hourly_maps_wmo_codes_to_meteostat_coco():
    hourly = fake_hourly(
        time=["2026-10-22T10:00", "2026-10-22T11:00", "2026-10-22T12:00"],
        **{k: v * 3 for k, v in fake_hourly().items()
           if k not in ("time", "weather_code")},
        weather_code=[0, 75, 95],
    )

    records = WeatherForecastExtractor()._parse_hourly(hourly)

    assert [r["coco"] for r in records] == [1, 16, 25]


def test_parse_hourly_keeps_missing_or_unknown_codes_as_none():
    hourly = fake_hourly(
        time=["2026-10-22T10:00", "2026-10-22T11:00"],
        **{k: v * 2 for k, v in fake_hourly().items()
           if k not in ("time", "weather_code")},
        weather_code=[None, 42],
    )

    records = WeatherForecastExtractor()._parse_hourly(hourly)

    assert [r["coco"] for r in records] == [None, None]
