import requests
import pandas as pd

URL = "https://etalab.github.io/jours-feries-france-data/json/metropole.json"


def extract_public_holidays() -> pd.DataFrame:
    """Extract public holidays from API and return a DataFrame."""

    response = requests.get(URL, timeout=10)
    response.raise_for_status()
    data = response.json()

    df = pd.DataFrame(
        [{"date": date, "nom": name} for date, name in data.items()]
    )

    df["date"] = pd.to_datetime(df["date"])
    df["is_holiday"] = 1

    return df