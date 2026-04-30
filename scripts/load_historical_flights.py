from src.extract.flights import FlightsExtractor
from src.config.settings import Settings

if __name__ == "__main__":
    extractor = FlightsExtractor()
    extractor.fetch_historical(
        start_date=Settings.FLIGHTS_HISTORY_START,
        end_date="2026-04-29"
    )
