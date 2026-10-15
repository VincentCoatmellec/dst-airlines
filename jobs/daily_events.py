""" Fetches contextual disruption events (strikes, protests, closures...)
for the destination airports. Resumes from a watermark (the last date
successfully processed, see src/models/job_watermarks.py) instead of
resuming after MAX(event_date) or the first day with no rows: unlike
flights or weather, a day can legitimately have zero matching articles, so
"no rows for that day" doesn't mean "never processed" — only an explicit
watermark can tell the two apart. Catches up FIXED_START_DATE..yesterday
7 days at a time per run, same pace as jobs/daily_flights.py.
"""
from datetime import date, datetime, timedelta
from typing import cast

from sqlalchemy.dialects.postgresql import insert as pg_insert

from src.config.database import db
from src.config.logging_config import setup_logging
from src.extract.events import EventsExtractor
from src.extract.events_gdelt import GDELTEventsExtractor
from src.models.job_watermarks import JobWatermark

JOB_NAME = "daily_events"

# Same starting point as flights (see jobs/daily_flights.py, FIXED_START_DATE)
FIXED_START_DATE = "2026-03-30"

# Event Registry's free plan reliably covers roughly the last 30 days
EVENT_REGISTRY_WINDOW_DAYS = 30

if __name__ == "__main__":
    setup_logging()

    session = db.SessionLocal()
    try:
        watermark = session.get(JobWatermark, JOB_NAME)
        if watermark is None:
            start_date = datetime.strptime(FIXED_START_DATE, "%Y-%m-%d").date()
        else:
            start_date = cast(date, watermark.last_processed_date) + timedelta(days=1)
    finally:
        session.close()

    end_date = start_date + timedelta(days=7)

    yesterday = (datetime.now() - timedelta(days=1)).date()
    if end_date > yesterday:
        end_date = yesterday

    if start_date > yesterday:
        print("Events data is already up to date. Nothing to load.")
    else:
        recent_cutoff = datetime.now().date() - timedelta(days=EVENT_REGISTRY_WINDOW_DAYS)
        archive_ok = True
        recent_ok = True

        # Archive portion (older than ~30 days): GDELT, the only source with
        # a deep enough history to cover it.
        if start_date < recent_cutoff:
            archive_end = min(end_date, recent_cutoff - timedelta(days=1))
            print(f"Loading archive events via GDELT from {start_date} to {archive_end}")
            archive_successes, archive_attempts = GDELTEventsExtractor().fetch_historical(
                start_date.strftime("%Y-%m-%d"), archive_end.strftime("%Y-%m-%d"))
            # GDELT's free global quota is shared with every other user and
            # rarely lets all 15 requests succeed in one run (observed for
            # weeks in production) — requiring 100% here would mean the
            # archive never advances at all. Any success is enough to move
            # on, accepting that some destination/keyword combos for this
            # window may permanently be missing (a secondary, contextual
            # data source — not worth blocking progress over).
            archive_ok = archive_successes > 0
            print(f"GDELT: {archive_successes}/{archive_attempts} succeeded")

        # Recent portion (last ~30 days): Event Registry, individual quota.
        recent_start = max(start_date, recent_cutoff)
        if recent_start <= end_date:
            print(f"Loading recent events via Event Registry from {recent_start} to {end_date}")
            recent_successes, recent_attempts = EventsExtractor().fetch_historical(
                recent_start.strftime("%Y-%m-%d"), end_date.strftime("%Y-%m-%d"))
            recent_ok = recent_successes == recent_attempts
            print(f"Event Registry: {recent_successes}/{recent_attempts} succeeded")

        if not archive_ok or not recent_ok:
            print("Not every request succeeded for this window — not advancing "
                  "the watermark, will retry the same window next run.")
        else:
            with db.get_session() as session:
                stmt = pg_insert(JobWatermark).values(
                    job_name=JOB_NAME,
                    last_processed_date=end_date,
                    updated_at=datetime.now(),
                ).on_conflict_do_update(
                    index_elements=["job_name"],
                    set_={"last_processed_date": end_date, "updated_at": datetime.now()},
                )
                session.execute(stmt)

            print("Loading completed!")
