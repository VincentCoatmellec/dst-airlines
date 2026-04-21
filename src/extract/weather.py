""" Module for extracting weather data from Meteostat API for CDG airport."""
import logging
import time
from datetime import datetime, timedelta

from extract.base_extractor import BaseExtractor
from src.config.urls import URLS
from src.config.api import APIConfig
from src.models.weather import RawWeather

logging.basicConfig(level=logging.INFO,
                    format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)


class WeatherExtractor(BaseExtractor):
    """ Extractor for fetching weather data from Meteostat API for CDG airport. """

    LAT = "49.0097"
    LON = "2.5486"
    TZ = "Europe/Paris"
    STATION_ID = "07157"

    def __init__(self):
        super().__init__()
        self.headers = {
            "x-rapidapi-key": APIConfig.RAPIDAPI_KEY,
            "x-rapidapi-host": APIConfig.RAPIDAPI_HOST
        }

    def fetch_historical(self, start_date: str, end_date: str) -> None:
        """ Get historical weather data for CDG station between start_date and end_date, 
        and insert into PostgreSQL.

        Args:
            start_date: Start date (YYYY-MM-DD)
            end_date: End date (YYYY-MM-DD)
        """
        start = datetime.strptime(start_date, "%Y-%m-%d")
        end = datetime.strptime(end_date, "%Y-%m-%d")
        current = start

        while current < end:
            chunk_end = min(current + timedelta(days=29), end)

            logger.info(
                f"Obtaining weather data from {current.strftime('%Y-%m-%d')} to {chunk_end.strftime('%Y-%m-%d')}")

            params = {
                "lat": self.LAT,
                "lon": self.LON,
                "start": current.strftime("%Y-%m-%d"),
                "end": chunk_end.strftime("%Y-%m-%d"),
                "tz": self.TZ
            }

            data = self.fetch(URLS["meteostat"]["hourly_weather"], params)
            records = data.get("data", [])
            logger.info(f"{len(records)} records retrieved")
            self._insert_records(records)

            time.sleep(1)

            current = chunk_end + timedelta(days=1)

    def fetch_daily(self) -> None:
        """Get the weather data for yesterday and insert into PostgreSQL."""
        yesterday = (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d")
        logger.info(f"Fetching weather data for yesterday : {yesterday}")
        self.fetch_historical(start_date=yesterday, end_date=yesterday)

    def _insert_records(self, records: list) -> None:
        """Insert the records into PostgreSQL.

        Args:
            records: List of weather records
        """
        session = self.SessionLocal()
        try:
            inserted = 0
            skipped = 0

            for record in records:
                exists = session.query(RawWeather).filter_by(
                    time=record["time"]
                ).first()

                if not exists:
                    weather = RawWeather(
                        station_id=self.STATION_ID,
                        time=record.get("time"),
                        temp=record.get("temp"),
                        dwpt=record.get("dwpt"),
                        rhum=record.get("rhum"),
                        prcp=record.get("prcp"),
                        snow=record.get("snow"),
                        wdir=record.get("wdir"),
                        wspd=record.get("wspd"),
                        wpgt=record.get("wpgt"),
                        pres=record.get("pres"),
                        tsun=record.get("tsun"),
                        coco=record.get("coco")
                    )
                    session.add(weather)
                    inserted += 1
                else:
                    skipped += 1

            session.commit()
            logger.info(f"{inserted} inserted, {skipped} already exist")

        except Exception as e:
            session.rollback()
            logger.error(f"Error inserting records: {e}")
            raise
        finally:
            session.close()

    def extract(self) -> None:
        """Implementation of the abstract method — runs fetch_daily by default."""
        self.fetch_daily()
