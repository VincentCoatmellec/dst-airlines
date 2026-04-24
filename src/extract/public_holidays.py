import requests
import pandas as pd
from src.config.urls import URLS

def extract_public_holidays(url: str) -> pd.DataFrame:
    """Extract and format public holidays data from a JSON API.
    This function retrieves public holidays from a given API endpoint,
    converts the JSON response into a pandas DataFrame, and applies
    basic transformations:
    - Convert date column to datetime
    - Add a binary flag indicating a public holiday

    Parameters
    ----------
    url : str
        API endpoint returning public holidays data as a JSON object
        with date keys and holiday names as values.

    Returns
    -------
    pd.DataFrame
        DataFrame with the following columns:
        - date (datetime64[ns]): holiday date
        - nom (str): holiday name (original API field)
        - is_holiday (int): flag (1 = public holiday)."""

    response = requests.get(url, timeout=10)
    response.raise_for_status()
    data = response.json()

    df = pd.DataFrame(
        [{"date": date, "nom": name} for date, name in data.items()]
    )

    df["date"] = pd.to_datetime(df["date"])
    df["is_holiday"] = 1

    return df

