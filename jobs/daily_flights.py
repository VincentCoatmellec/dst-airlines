from src.extract.flights import FlightsExtractor

if __name__ == "__main__":
    extractor = FlightsExtractor()
    extractor.fetch_daily()
