""" This script is used to load historical weather data for the CDG station. 
It first inserts the CDG station into the database and then fetches the historical 
weather data for the specified date range.
"""

from src.extract.stations import StationExtractor
from src.extract.weather import WeatherExtractor

if __name__ == "__main__":
    StationExtractor().insert_station(StationExtractor.CDG)
    WeatherExtractor().fetch_historical("2026-01-01", "2026-04-26")
