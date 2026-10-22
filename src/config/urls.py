# This file contains the URLs for the APIs used in the project.
URLS = {
    "air_france": {
        "flights_status": "https://api.airfranceklm.com/opendata/flightstatus"
    },
    "meteostat": {
        "hourly_weather": "https://meteostat.p.rapidapi.com/point/hourly"
    },
    "open_meteo": {
        "forecast": "https://api.open-meteo.com/v1/forecast"
    },
    "public_holidays": {
        "france": "https://etalab.github.io/jours-feries-france-data/json/metropole.json"
    },
    "school_holidays": {
        "france": "https://data.education.gouv.fr/api/v2/catalog/datasets/fr-en-calendrier-scolaire/records?"
    },
    "gdelt": {
        "doc_api": "https://api.gdeltproject.org/api/v2/doc/doc"
    },
    "event_registry": {
        "get_articles": "https://eventregistry.org/api/v1/article/getArticles"
    }
}

if __name__ == "__main__":
    print(URLS["air_france"]["flights_status"])
