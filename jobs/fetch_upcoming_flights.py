""" Fetches upcoming flights (today .. today + UPCOMING_WINDOW_DAYS) and
stores them in raw_flights, same table as past flights — scheduled-flight
fields get populated now, actual/delay fields stay empty until the flight
actually happens and the regular daily_flights job fills them in (same
row, upserted via ON CONFLICT DO UPDATE, no duplication).
"""
from datetime import datetime, timedelta

from src.config.logging_config import setup_logging
from src.extract.flights import FlightsExtractor

UPCOMING_WINDOW_DAYS = 3

if __name__ == "__main__":
    setup_logging()

    start_date = datetime.now().date()
    end_date = start_date + timedelta(days=UPCOMING_WINDOW_DAYS)

    print(f"Fetching upcoming flights from {start_date} to {end_date}")
    FlightsExtractor().fetch_historical(
        start_date.strftime("%Y-%m-%d"), end_date.strftime("%Y-%m-%d")
    )
