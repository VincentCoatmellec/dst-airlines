from sqlalchemy import Column, Date, DateTime, String

from src.config.database import Base


class JobWatermark(Base):
    """ Tracks, per job, the last date successfully processed — independent
    of whether that run actually inserted any rows. Lets a job resume
    correctly even when some days legitimately produce zero results (see
    jobs/daily_events.py). """
    __tablename__ = "job_watermarks"

    job_name = Column(String, primary_key=True)
    last_processed_date = Column(Date, nullable=False)
    updated_at = Column(DateTime, nullable=False)

    def __repr__(self):
        return f"<JobWatermark(job_name={self.job_name!r}, last_processed_date={self.last_processed_date})>"
