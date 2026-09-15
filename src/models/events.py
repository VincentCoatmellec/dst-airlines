""" This module defines the RawEvents model for storing raw contextual
disruption events (strikes, protests, closures...) in PostgreSQL.

The `raw` column keeps the full, unmodified article payload as returned by
the source API (Event Registry or GDELT) in JSONB: their response shapes
differ and can change over time, so we avoid hand-picking a fixed set of
columns for it and rely on JSONB's flexible schema instead — the same
reasoning that motivated using a document store originally, without needing
a separate database for it.
"""
from sqlalchemy import Column, String, Date, DateTime
from sqlalchemy.dialects.postgresql import ARRAY, JSONB

from src.config.database import Base


class RawEvents(Base):
    __tablename__ = "raw_events"

    id = Column(String, primary_key=True)  # article uri/url, dedup key
    source = Column(String, nullable=False)  # "event_registry" or "gdelt"
    destination = Column(String, nullable=False)  # LHR / NCE / LIS
    event_date = Column(Date, nullable=True)  # normalized publish date, used to join with flights
    matched_keywords = Column(ARRAY(String), nullable=True)
    raw = Column(JSONB, nullable=False)
    fetched_at = Column(DateTime, nullable=False)

    def __repr__(self):
        return f"<RawEvents(id={self.id}, source={self.source}, destination={self.destination}, event_date={self.event_date})>"
