# This file contains the URLs for the APIs used in the project.
URLS = {
    "air_france": {
        "flights_status": "https://api.airfranceklm.com/opendata/flightstatus"
    },
    "meteostat": {
        "hourly_weather": "https://meteostat.p.rapidapi.com/point/hourly"
    }
}

if __name__ == "__main__":
    print(URLS["air_france"]["flights_status"])
