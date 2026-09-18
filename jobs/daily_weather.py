from src.config.logging_config import setup_logging
from src.extract.weather import WeatherExtractor

if __name__ == "__main__":
    setup_logging()
    extractor = WeatherExtractor()
    extractor.fetch_daily()
