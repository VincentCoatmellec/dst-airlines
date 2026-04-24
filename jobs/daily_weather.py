from src.extract.weather import WeatherExtractor

if __name__ == "__main__":
    extractor = WeatherExtractor()
    extractor.fetch_daily()
