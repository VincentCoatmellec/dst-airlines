from src.config.logging_config import setup_logging
from src.extract.events import EventsExtractor

if __name__ == "__main__":
    setup_logging()
    extractor = EventsExtractor()
    extractor.fetch_daily()
