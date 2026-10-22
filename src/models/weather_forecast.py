""" This module defines the RawWeatherForecast model for storing hourly
weather forecasts (Open-Meteo) for upcoming flights. Kept separate from
raw_weather on purpose: raw_weather holds observed weather, and
jobs/daily_weather.py considers a day loaded as soon as it has any row
there, so mixing forecasts in would stop observed data from being fetched.
"""
from sqlalchemy import Column, Integer, Float, String, DateTime, ForeignKey

from src.config.database import Base


class RawWeatherForecast(Base):
    __tablename__ = "raw_weather_forecast"

    id = Column(Integer, primary_key=True, autoincrement=True)
    station_id = Column(String, ForeignKey("stations.id"), nullable=False)
    # Local time (Europe/Paris), same convention as raw_weather.time
    time = Column(DateTime, nullable=False, unique=True)
    # When this forecast was fetched — the row is overwritten by each run,
    # so it always holds the most recent forecast for that hour.
    fetched_at = Column(DateTime, nullable=False)
    # Same columns and units as raw_weather (Meteostat), so the model
    # sees identical features whether weather is observed or forecast.
    temp = Column(Float, nullable=True)
    dwpt = Column(Float, nullable=True)
    rhum = Column(Integer, nullable=True)
    prcp = Column(Float, nullable=True)
    wdir = Column(Integer, nullable=True)
    wspd = Column(Float, nullable=True)
    wpgt = Column(Float, nullable=True)
    pres = Column(Float, nullable=True)
    coco = Column(Integer, nullable=True)

    def __repr__(self):
        return f"<RawWeatherForecast(time={self.time}, temp={self.temp}, wspd={self.wspd})>"
