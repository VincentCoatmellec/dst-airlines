import requests
from src.config.paths import RAW_DATA_DIR
from src.config.urls import APIUrls
from src.config.api import APIConfig
from src.etl.utils.file_utils import save_json


def fetch_hourly_weather(start_date: str, end_date: str) -> dict:
    url = APIUrls.HOURLY_WEATHER_URL

    # Example coordinates for Paris Charles de Gaulle Airport
    querystring = {
        "lat": "49.0097",
        "lon": "2.5486",
        "start": start_date,
        "end": end_date,
        "tz": "Europe/Paris"
    }

    headers = {
        "x-rapidapi-key": APIConfig.RAPIDAPI_KEY,
        "x-rapidapi-host": APIConfig.RAPIDAPI_HOST
    }

    response = requests.get(url, headers=headers, params=querystring)

    if response.status_code == 200:
        weather_data = response.json()
        save_json(weather_data, f'{RAW_DATA_DIR}/weather_data.json')
        return weather_data
    else:
        raise Exception(
            f"Erreur Meteostat API : {response.status_code}\n{response.text}"
        )
