""" Incrementally syncs the `dev` schema from `public` (prod), within the
same `vols_db` database. Only new rows are copied (ON CONFLICT DO NOTHING
on each table's unique key) — existing rows in `dev` are never touched or
duplicated, so this is safe to run repeatedly (e.g. on a daily cron).

Requires the `dev` schema and its tables to already exist (see
VM/creation-schema-dev.md) and the DB role running this job to have SELECT
on `public.*` and INSERT on `dev.*`.
"""
import logging
from typing import cast

from sqlalchemy import CursorResult, text

from src.config.database import db

logging.basicConfig(level=logging.INFO,
                    format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

# Each entry: (label, target columns, conflict key)
# Columns are listed explicitly (rather than SELECT *) to skip
# auto-incremented id columns, which dev must generate on its own.
SYNC_STATEMENTS = [
    (
        "public_holidays",
        """
        INSERT INTO dev.public_holidays (date, nom, is_holiday)
        SELECT date, nom, is_holiday FROM public.public_holidays
        ON CONFLICT (date) DO NOTHING
        """,
    ),
    (
        "school_holidays",
        """
        INSERT INTO dev.school_holidays
            (description, population, start_date, end_date, location, zones, school_year)
        SELECT description, population, start_date, end_date, location, zones, school_year
        FROM public.school_holidays
        ON CONFLICT (description, start_date, end_date) DO NOTHING
        """,
    ),
    (
        "stations",
        """
        INSERT INTO dev.stations
        SELECT * FROM public.stations
        ON CONFLICT (id) DO NOTHING
        """,
    ),
    (
        "raw_weather",
        """
        INSERT INTO dev.raw_weather
            (station_id, time, temp, dwpt, rhum, prcp, snow, wdir, wspd, wpgt, pres, tsun, coco)
        SELECT station_id, time, temp, dwpt, rhum, prcp, snow, wdir, wspd, wpgt, pres, tsun, coco
        FROM public.raw_weather
        ON CONFLICT (time) DO NOTHING
        """,
    ),
    (
        "raw_flights",
        """
        INSERT INTO dev.raw_flights
        SELECT * FROM public.raw_flights
        ON CONFLICT (id) DO NOTHING
        """,
    ),
]


def sync_dev_schema() -> None:
    """ Runs every incremental sync statement and logs how many rows were
    inserted per table. """
    with db.get_session() as session:
        for label, statement in SYNC_STATEMENTS:
            result = cast(CursorResult, session.execute(text(statement)))
            logger.info(f"{label}: {result.rowcount} new row(s) synced into dev")


if __name__ == "__main__":
    sync_dev_schema()
