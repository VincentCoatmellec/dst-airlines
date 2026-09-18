""" Fetches contextual disruption events (strikes, protests, closures...)
for the destination airports. Resumes from the day after the last event in
raw_events (see jobs/daily_flights.py for the same idea) instead of always
fetching the last 24h: this catches up automatically if there's a backlog,
and once caught up, naturally reduces to just fetching since yesterday.

Event Registry's free plan only reliably exposes roughly the last 30 days
of articles (verified empirically: 30 days back returns results, 60+ days
returns none). GDELT is used instead for anything older than that, since
its archive goes back much further — its shared global rate limit is
respected with a longer delay between requests (see events_gdelt.py).
Event Registry stays the source for the recent window (individual,
predictable quota).
"""
from datetime import datetime, timedelta

from sqlalchemy import text

from src.config.database import db
from src.config.logging_config import setup_logging
from src.extract.events import EventsExtractor
from src.extract.events_gdelt import GDELTEventsExtractor

# Same starting point as flights (see jobs/daily_flights.py, FIXED_START_DATE)
FIXED_START_DATE = "2026-01-11"

# Event Registry's free plan reliably covers roughly the last 30 days
EVENT_REGISTRY_WINDOW_DAYS = 30

if __name__ == "__main__":
    setup_logging()

    session = db.SessionLocal()
    try:
        result = session.execute(
            text(f'SELECT MAX(event_date) FROM "{db.config.schema}".raw_events')
        ).scalar()
    finally:
        session.close()

    fixed_start = datetime.strptime(FIXED_START_DATE, "%Y-%m-%d").date()
    if result is None or result < fixed_start:
        start_date = fixed_start
    else:
        start_date = result + timedelta(days=1)

    end_date = (datetime.now() - timedelta(days=1)).date()

    if start_date > end_date:
        print("Events data is already up to date. Nothing to load.")
    else:
        recent_cutoff = datetime.now().date() - timedelta(days=EVENT_REGISTRY_WINDOW_DAYS)

        # Archive portion (older than ~30 days): GDELT, the only source with
        # a deep enough history to cover it.
        if start_date < recent_cutoff:
            archive_end = min(end_date, recent_cutoff - timedelta(days=1))
            print(f"Loading archive events via GDELT from {start_date} to {archive_end}")
            GDELTEventsExtractor().fetch_historical(
                start_date.strftime("%Y-%m-%d"), archive_end.strftime("%Y-%m-%d"))

        # Recent portion (last ~30 days): Event Registry, individual quota.
        recent_start = max(start_date, recent_cutoff)
        if recent_start <= end_date:
            print(f"Loading recent events via Event Registry from {recent_start} to {end_date}")
            EventsExtractor().fetch_historical(
                recent_start.strftime("%Y-%m-%d"), end_date.strftime("%Y-%m-%d"))

        print("Loading completed!")
