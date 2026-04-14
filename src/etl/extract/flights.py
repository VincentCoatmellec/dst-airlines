import requests
import time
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
            "destination": dest,
            "pageNumber": 0,  # Commence à la première page
            "pageSize": 100   # Nombre de résultats par page
        }

        headers = {
            "API-Key": APIConfig.API_AFDP_KEY,
            "Accept": "application/hal+json"
        }

        flights_data = []
        while True:
            response = requests.get(url, headers=headers, params=params)
            if response.status_code != 200:
                raise Exception(
                    f"Erreur AF API pour {dest} : {response.status_code}\n{response.text}")

            page_data = response.json()
            # ou page_data.get("data", [])
            flights_data.extend(page_data.get("flightLegs", []))

            # Vérifie s'il y a une page suivante
            if params["pageNumber"] >= page_data["page"]["totalPages"] - 1:
                break

            params["pageNumber"] += 1  # Passe à la page suivante
            time.sleep(2)  # Pause pour respecter les limites de l'API

        all_flights_data[dest] = flights_data

    # Enregistre toutes les données dans un seul fichier JSON
    save_json(all_flights_data, f'{RAW_DATA_DIR}/flight_status_combined.json')
    return all_flights_data
