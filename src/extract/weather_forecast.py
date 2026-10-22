""" Module for extracting hourly weather forecasts from Open-Meteo for CDG
airport, used to predict delays on upcoming flights. """
import logging
from datetime import datetime

from sqlalchemy.dialects.postgresql import insert as pg_insert

from src.extract.base_extractor import BaseExtractor
from src.config.urls import URLS
from src.models.weather_forecast import RawWeatherForecast

logger = logging.getLogger(__name__)

# Open-Meteo returns WMO weather codes, while the model was trained on
# Meteostat condition codes (coco) — this maps one onto the other.
# https://open-meteo.com/en/docs (WMO) / https://dev.meteostat.net/formats.html (coco)
WMO_TO_COCO = {
    0: 1,    # clear sky -> clear
    1: 2,    # mainly clear -> fair
    2: 3,    # partly cloudy -> cloudy
    3: 4,    # overcast -> overcast
    45: 5,   # fog -> fog
    48: 6,   # depositing rime fog -> freezing fog
    51: 7,   # light drizzle -> light rain
    53: 7,   # moderate drizzle -> light rain
    55: 8,   # dense drizzle -> rain
    56: 10,  # light freezing drizzle -> freezing rain
    57: 11,  # dense freezing drizzle -> heavy freezing rain
    61: 7,   # slight rain -> light rain
    63: 8,   # moderate rain -> rain
    65: 9,   # heavy rain -> heavy rain
    66: 10,  # light freezing rain -> freezing rain
    67: 11,  # heavy freezing rain -> heavy freezing rain
    71: 14,  # slight snowfall -> light snowfall
    73: 15,  # moderate snowfall -> snowfall
    75: 16,  # heavy snowfall -> heavy snowfall
    77: 14,  # snow grains -> light snowfall
    80: 17,  # slight rain showers -> rain shower
    81: 17,  # moderate rain showers -> rain shower
    82: 18,  # violent rain showers -> heavy rain shower
    85: 21,  # slight snow showers -> snow shower
    86: 22,  # heavy snow showers -> heavy snow shower
    95: 25,  # thunderstorm -> thunderstorm
    96: 26,  # thunderstorm with slight hail -> heavy thunderstorm
    99: 26,  # thunderstorm with heavy hail -> heavy thunderstorm
}

HOURLY_VARIABLES = [
    "temperature_2m", "dew_point_2m", "relative_humidity_2m",
    "precipitation", "wind_direction_10m", "wind_speed_10m",
    "wind_gusts_10m", "pressure_msl", "weather_code",
]


class WeatherForecastExtractor(BaseExtractor):
    """ Extractor for fetching hourly weather forecasts from Open-Meteo
    for CDG airport (no API key needed). """

    LAT = "49.0097"
    LON = "2.5486"
    TZ = "Europe/Paris"
    STATION_ID = "07157"

    def fetch_forecast(self, forecast_days: int) -> None:
        """ Get the hourly forecast from today to today + forecast_days - 1,
        and upsert it into PostgreSQL.

        Args:
            forecast_days: Number of days to fetch, today included (max 16)
        """
        params = {
            "latitude": self.LAT,
            "longitude": self.LON,
            "hourly": ",".join(HOURLY_VARIABLES),
            "timezone": self.TZ,
            "forecast_days": forecast_days,
        }

        data = self.fetch(URLS["open_meteo"]["forecast"], params)
        records = self._parse_hourly(data.get("hourly", {}))
        logger.info(f"{len(records)} forecast records retrieved")
        self._insert_records(records)

    def _parse_hourly(self, hourly: dict) -> list:
        """ Turn Open-Meteo's column-oriented payload (one list per variable)
        into one record per hour, with raw_weather column names.

        Args:
            hourly: The "hourly" block of the Open-Meteo response

        Returns:
            List of weather records, one per hour
        """
        records = []
        for i, time in enumerate(hourly.get("time", [])):
            weather_code = hourly["weather_code"][i]
            records.append({
                "time": time,
                "temp": hourly["temperature_2m"][i],
                "dwpt": hourly["dew_point_2m"][i],
                "rhum": hourly["relative_humidity_2m"][i],
                "prcp": hourly["precipitation"][i],
                "wdir": hourly["wind_direction_10m"][i],
                "wspd": hourly["wind_speed_10m"][i],
                "wpgt": hourly["wind_gusts_10m"][i],
                "pres": hourly["pressure_msl"][i],
                "coco": WMO_TO_COCO.get(weather_code) if weather_code is not None else None,
            })
        return records

    def _insert_records(self, records: list) -> None:
        """ Upsert forecast records into PostgreSQL: a newer run overwrites
        the forecast already stored for the same hour.

        Args:
            records: List of forecast records to upsert
        """
        session = self.SessionLocal()
        fetched_at = datetime.now()
        try:
            upserted = 0

            for record in records:
                values = {**record, "station_id": self.STATION_ID, "fetched_at": fetched_at}
                stmt = pg_insert(RawWeatherForecast).values(**values).on_conflict_do_update(
                    index_elements=["time"],
                    set_={k: v for k, v in values.items() if k != "time"},
                )

                session.execute(stmt)
                upserted += 1

            session.commit()
            logger.info(f"{upserted} records upserted into RawWeatherForecast")

        except Exception as e:
            session.rollback()
            logger.error(f"Error inserting records : {e}")
            raise
        finally:
            session.close()

    def extract(self) -> None:
        """Implementation of the abstract method — fetches today + 4 days by default."""
        self.fetch_forecast(forecast_days=5)
