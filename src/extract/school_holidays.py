import requests
import pandas as pd

URL = "https://data.education.gouv.fr/api/explore/v2.1/catalog/datasets/fr-en-calendrier-scolaire/records"


def extract_school_holidays() -> pd.DataFrame:
    """Extract school holidays from API and return a DataFrame."""

    response = requests.get(URL, timeout=10)
    response.raise_for_status()
    data = response.json()

    df = pd.DataFrame(data["results"])

    # Nettoyage / typage
    df["start_date"] = pd.to_datetime(df["start_date"])
    df["end_date"] = pd.to_datetime(df["end_date"])

    return df