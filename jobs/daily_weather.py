""" Fetches CDG weather data. Resumes from the first missing day starting
at FIXED_START_DATE (see jobs/daily_flights.py for the same idea) instead
of always fetching yesterday: this catches up automatically if there's a
backlog, and once caught up, naturally reduces to just fetching yesterday.
"""
from datetime import datetime, timedelta

from sqlalchemy import text

from src.config.database import db
from src.config.logging_config import setup_logging
from src.extract.stations import StationExtractor
from src.extract.weather import WeatherExtractor

FIXED_START_DATE = "2026-01-01"

if __name__ == "__main__":
    setup_logging()

    StationExtractor().insert_station(StationExtractor.CDG)

    yesterday = (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d")

    # First day, from FIXED_START_DATE onward, with no weather data at all
    # yet — the real backfill frontier, regardless of any more recent tail
    # already inserted by a previous run.
    session = db.SessionLocal()
    try:
        result = session.execute(
            text(
                f"""
                SELECT gs::date FROM generate_series(
                    CAST(:start_date AS date), CAST(:yesterday AS date), interval '1 day'
                ) AS gs
                LEFT JOIN (
                    SELECT DISTINCT date_trunc('day', time) AS d
                    FROM "{db.config.schema}".raw_weather
                ) t ON gs::date = t.d
                WHERE t.d IS NULL
                ORDER BY gs
                LIMIT 1
                """
            ),
            {"start_date": FIXED_START_DATE, "yesterday": yesterday},
        ).scalar()
    finally:
        session.close()

    if result is None:
        print("Weather data is already up to date. Nothing to load.")
    else:
        start_date = result.strftime("%Y-%m-%d")
        end_date = (datetime.strptime(start_date, "%Y-%m-%d") +
                    timedelta(days=30)).strftime("%Y-%m-%d")
        if end_date > yesterday:
            end_date = yesterday

        print(f"Loading weather data from {start_date} to {end_date}")
        WeatherExtractor().fetch_historical(start_date=start_date, end_date=end_date)
