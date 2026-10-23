""" Loads past CDG flights day by day, resuming from its own bookmark in
job_watermarks rather than MAX(flight_schedule_date): raw_flights also holds
upcoming flights (jobs/fetch_upcoming_flights.py), whose future dates would
make this job believe it is already up to date and skip past days. """
from datetime import datetime, timedelta

from src.config.logging_config import setup_logging
from src.extract.flights import FlightsExtractor
from src.utils.watermarks import advance_watermark, get_watermark

JOB_NAME = "daily_flights"
FIXED_START_DATE = "2026-03-31"

if __name__ == "__main__":
    setup_logging()

    watermark = get_watermark(JOB_NAME)
    start_date = (
        watermark + timedelta(days=1) if watermark
        else datetime.strptime(FIXED_START_DATE, "%Y-%m-%d").date()
    )
    yesterday = (datetime.now() - timedelta(days=1)).date()
    end_date = min(start_date + timedelta(days=7), yesterday)

    if start_date > yesterday:
        print("Flights data is already up to date. Nothing to load.")
    else:
        print(f"Loading flights data from {start_date} to {end_date}")
        extractor = FlightsExtractor()
        day = start_date
        while day <= end_date:
            day_str = day.strftime("%Y-%m-%d")
            extractor.fetch_historical(start_date=day_str, end_date=day_str)
            advance_watermark(JOB_NAME, day)
            day += timedelta(days=1)
