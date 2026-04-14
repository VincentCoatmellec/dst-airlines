from src.etl.extract.flights import fetch_flights
from src.etl.extract.weather import fetch_hourly_weather


if __name__ == "__main__":
    try:
        # Data extraction
        start_date = "2025-07-27T00:00:00.000Z"
        end_date = "2026-01-22T23:59:59.000Z"
        flights_data = fetch_flights(start_date, end_date)
        print("Flights data fetched successfully.")

        start_date = "2025-07-27"
        end_date = "2025-07-22"
        weather_data = fetch_hourly_weather(start_date, end_date)
        print("Weather data fetched successfully.")

    except Exception as e:
        print(f"Erreur : {e}")
