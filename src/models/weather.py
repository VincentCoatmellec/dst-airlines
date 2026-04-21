""" This module defines the RawWeather model for storing raw weather data in the database. """
from sqlalchemy import Column, Integer, Float, String, DateTime, ForeignKey

from src.config.database import Base


class RawWeather(Base):
    __tablename__ = "raw_weather"

    id = Column(Integer, primary_key=True, autoincrement=True)
    station_id = Column(String, ForeignKey("stations.id"), nullable=False)
    time = Column(DateTime, nullable=False, unique=True)
    temp = Column(Float, nullable=True)
    dwpt = Column(Float, nullable=True)
    rhum = Column(Integer, nullable=True)
    prcp = Column(Float, nullable=True)
    snow = Column(Integer, nullable=True)
    wdir = Column(Integer, nullable=True)
    wspd = Column(Float, nullable=True)
    wpgt = Column(Float, nullable=True)
    pres = Column(Float, nullable=True)
    tsun = Column(Integer, nullable=True)
    coco = Column(Integer, nullable=True)

    def __repr__(self):
        return f"<RawWeather(time={self.time}, temp={self.temp}, wspd={self.wspd})>"
