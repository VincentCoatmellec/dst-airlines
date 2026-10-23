""" Read and advance per-job bookmarks ("last date processed") stored in
the job_watermarks table (see src/models/job_watermarks.py). """
from datetime import date, datetime
from typing import cast

from sqlalchemy.dialects.postgresql import insert as pg_insert

from src.config.database import db
from src.models.job_watermarks import JobWatermark


def get_watermark(job_name: str) -> date | None:
    session = db.SessionLocal()
    try:
        watermark = session.get(JobWatermark, job_name)
        return cast(date, watermark.last_processed_date) if watermark else None
    finally:
        session.close()


def advance_watermark(job_name: str, processed_date: date) -> None:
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
