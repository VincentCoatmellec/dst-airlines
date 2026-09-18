from datetime import datetime, timedelta
from sqlalchemy import text
from src.extract.flights import FlightsExtractor
from src.config.database import db
from src.config.logging_config import setup_logging

if __name__ == "__main__":
    setup_logging()

    # Get the last flight schedule date for origin 'CDG' from the database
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

    if result is None or result < datetime.strptime("2026-03-31", "%Y-%m-%d").date():
        start_date = "2026-03-31"
    else:
        start_date = (result + timedelta(days=1)).strftime("%Y-%m-%d")

    end_date = (datetime.strptime(start_date, "%Y-%m-%d") +
                timedelta(days=7)).strftime("%Y-%m-%d")

    yesterday = (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d")
    if end_date > yesterday:
        end_date = yesterday

    if start_date > yesterday:
        print("Historical data is already up to date. No new data to load.")
    else:
        print(f"Loading data from {start_date} to {end_date}")
        extractor = FlightsExtractor()
        extractor.fetch_historical(start_date=start_date, end_date=end_date)
