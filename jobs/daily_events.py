""" Fetches contextual disruption events (strikes, protests, closures...)
for the destination airports, from two independent sources tracked by two
separate watermarks (see src/models/job_watermarks.py):

- Event Registry covers the recent window (~last 30 days, individual,
  reliable quota) and is always kept up to date, regardless of how far
  behind the archive backfill below is.
- GDELT covers everything older than that (its free quota is shared
  globally and far less reliable) and crawls forward a small chunk at a
  time, independently, until it reaches the recent window — at which point
  it's no longer needed, since Event Registry already covers that period.

These used to share a single watermark, processing one continuous
timeline — but that meant recent event collection stalled completely
while the archive backfill was still working through old history (GDELT's
unreliability could keep it stuck for weeks), which defeats the point of
having a "recent, reliable" source in the first place.
"""
from datetime import date, datetime, timedelta
from typing import cast

from sqlalchemy.dialects.postgresql import insert as pg_insert

from src.config.database import db
from src.config.logging_config import setup_logging
from src.extract.events import EventsExtractor
from src.extract.events_gdelt import GDELTEventsExtractor
from src.models.job_watermarks import JobWatermark

ARCHIVE_JOB_NAME = "daily_events_archive"
RECENT_JOB_NAME = "daily_events_recent"

# Same starting point as flights (see jobs/daily_flights.py, FIXED_START_DATE)
FIXED_START_DATE = "2026-03-30"

# Event Registry's free plan reliably covers roughly the last 30 days
EVENT_REGISTRY_WINDOW_DAYS = 30

# How many days the archive backfill advances per run
ARCHIVE_CHUNK_DAYS = 7


def _get_watermark(job_name: str) -> date | None:
    session = db.SessionLocal()
    try:
        watermark = session.get(JobWatermark, job_name)
        return cast(date, watermark.last_processed_date) if watermark else None
    finally:
        session.close()


def _advance_watermark(job_name: str, processed_date: date) -> None:
    with db.get_session() as session:
        stmt = pg_insert(JobWatermark).values(
            job_name=job_name,
            last_processed_date=processed_date,
            updated_at=datetime.now(),
        ).on_conflict_do_update(
            index_elements=["job_name"],
            set_={"last_processed_date": processed_date, "updated_at": datetime.now()},
        )
        session.execute(stmt)


if __name__ == "__main__":
    setup_logging()

    yesterday = (datetime.now() - timedelta(days=1)).date()
    recent_cutoff = datetime.now().date() - timedelta(days=EVENT_REGISTRY_WINDOW_DAYS)

    # Recent portion: Event Registry, individual quota, reliable.
    recent_watermark = _get_watermark(RECENT_JOB_NAME)
    recent_start = max(
        recent_watermark + timedelta(days=1) if recent_watermark else recent_cutoff,
        recent_cutoff,
    )

    if recent_start > yesterday:
        print("Recent events are already up to date.")
    else:
        print(f"Loading recent events via Event Registry from {recent_start} to {yesterday}")
        recent_successes, recent_attempts = EventsExtractor().fetch_historical(
            recent_start.strftime("%Y-%m-%d"), yesterday.strftime("%Y-%m-%d"))
        print(f"Event Registry: {recent_successes}/{recent_attempts} succeeded")
        if recent_successes == recent_attempts:
            _advance_watermark(RECENT_JOB_NAME, yesterday)
        else:
            print("Not every request succeeded — recent watermark not "
                  "advanced, will retry the same window next run.")

    # Archive portion: GDELT, the only source with a deep enough history,
    # crawling forward independently until it reaches the recent window.
    archive_watermark = _get_watermark(ARCHIVE_JOB_NAME)
    archive_start = (
        archive_watermark + timedelta(days=1) if archive_watermark
        else datetime.strptime(FIXED_START_DATE, "%Y-%m-%d").date()
    )

    if archive_start >= recent_cutoff:
        print("Archive backfill complete — GDELT is no longer needed.")
    else:
        archive_end = min(
            archive_start + timedelta(days=ARCHIVE_CHUNK_DAYS),
            recent_cutoff - timedelta(days=1),
        )
        print(f"Loading archive events via GDELT from {archive_start} to {archive_end}")
        archive_successes, archive_attempts = GDELTEventsExtractor().fetch_historical(
            archive_start.strftime("%Y-%m-%d"), archive_end.strftime("%Y-%m-%d"))
        print(f"GDELT: {archive_successes}/{archive_attempts} succeeded")
        # GDELT's free global quota is shared with every other user and
        # rarely lets all requests succeed in one run (observed for weeks
        # in production) — requiring 100% here would mean the archive never
        # advances at all. Any success is enough to move on, accepting that
        # some destination/keyword combos for this window may permanently
        # be missing (a secondary, contextual data source — not worth
        # blocking progress over).
        if archive_successes > 0:
            _advance_watermark(ARCHIVE_JOB_NAME, archive_end)
        else:
            print("Every GDELT request failed — archive watermark not "
                  "advanced, will retry the same window next run.")
