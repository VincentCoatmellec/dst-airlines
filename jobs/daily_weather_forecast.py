""" Fetches the CDG hourly weather forecast from Open-Meteo over the same
window as jobs/fetch_upcoming_flights.py (today .. today +
UPCOMING_WINDOW_DAYS), so every upcoming flight has weather features to
predict delays from. Each run overwrites the forecast already stored for
the same hours with the most recent one.
"""
from jobs.fetch_upcoming_flights import UPCOMING_WINDOW_DAYS
from src.config.logging_config import setup_logging
from src.extract.stations import StationExtractor
from src.extract.weather_forecast import WeatherForecastExtractor

# Open-Meteo counts today as day 1, while the flights window is
# today + UPCOMING_WINDOW_DAYS (both ends included) — hence the +1. One
# extra day on top: flights are fetched per UTC day but weather is in
# Paris time, so the last flights of the window can depart just after
# local midnight, on the day after.
FORECAST_DAYS = UPCOMING_WINDOW_DAYS + 2

if __name__ == "__main__":
    setup_logging()

    StationExtractor().insert_station(StationExtractor.CDG)

    print(f"Fetching weather forecast for the next {FORECAST_DAYS} days")
    WeatherForecastExtractor().fetch_forecast(forecast_days=FORECAST_DAYS)
