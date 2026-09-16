from src.config.logging_config import setup_logging
from src.extract.flights import FlightsExtractor

if __name__ == "__main__":
    setup_logging()
    extractor = FlightsExtractor()
    extractor.fetch_daily()
