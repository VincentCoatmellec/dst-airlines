from datetime import datetime, timedelta

from sqlalchemy import text

from src.config.database import db
from src.config.logging_config import setup_logging
from src.extract.flights import FlightsExtractor

FIXED_START_DATE = "2026-03-31"

if __name__ == "__main__":
    setup_logging()

    session = db.SessionLocal()
    try:
        result = session.execute(
            text(
                f'SELECT MAX(flight_schedule_date) FROM "{db.config.schema}".raw_flights '
                "WHERE origin = 'CDG'"
            )
        ).scalar()
    finally:
        session.close()

    if result is None or result < datetime.strptime(FIXED_START_DATE, "%Y-%m-%d").date():
        start_date = FIXED_START_DATE
    else:
        start_date = (result + timedelta(days=1)).strftime("%Y-%m-%d")

    end_date = (datetime.strptime(start_date, "%Y-%m-%d") +
                timedelta(days=7)).strftime("%Y-%m-%d")

    yesterday = (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d")
    if end_date > yesterday:
        end_date = yesterday

    if start_date > yesterday:
        print("Flights data is already up to date. Nothing to load.")
    else:
        print(f"Loading flights data from {start_date} to {end_date}")
        FlightsExtractor().fetch_historical(start_date=start_date, end_date=end_date)
