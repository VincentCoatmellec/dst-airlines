import requests
from src.config.urls import APIUrls
from src.config.api import APIConfig
from src.etl.utils.file_utils import save_json
from src.config.paths import RAW_DATA_DIR


def fetch_flights(start_date: str, end_date: str) -> dict:
    url = APIUrls.FLIGHTS_STATUS_URL
    destinations = ["NCE", "LIS"]
    all_flights_data = {}

    for dest in destinations:
        params = {
            "startRange": start_date,
            "endRange": end_date,
            "origin": "CDG",
            "destination": dest
        }

        headers = {
            "API-Key": APIConfig.API_AFDP_KEY,
            "Accept": "application/hal+json"
        }

        response = requests.get(url, headers=headers, params=params)

        if response.status_code == 200:
            flights_data = response.json()
            all_flights_data[dest] = flights_data
        else:
            raise Exception(
                f"Erreur AF API pour {dest} : {response.status_code}\n{response.text}"
            )

    # Enregistre toutes les données dans un seul fichier JSON
    save_json(all_flights_data, f'{RAW_DATA_DIR}/flight_status_combined.json')
    return all_flights_data
