""" This module defines the Station model for the database. """
from sqlalchemy import Column, String, Float, Integer

from src.config.database import Base


class Station(Base):
    __tablename__ = "stations"

    id = Column(String, primary_key=True)
    name = Column(String, nullable=False)
    lat = Column(Float, nullable=False)
    lon = Column(Float, nullable=False)
    elevation = Column(Integer, nullable=True)
    timezone = Column(String, nullable=True)

    def __repr__(self):
        return f"<Station(id={self.id}, name={self.name})>"
