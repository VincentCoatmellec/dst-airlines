import requests
import pandas as pd
from src.config.urls import URLS


def extract_school_holidays(url: str) -> pd.DataFrame:
    """
    Extract raw school holidays data from an API.

    Parameters
    ----------
    url : str
        API endpoint returning school holidays data in JSON format.

    Returns
    -------
    pd.DataFrame
        Raw DataFrame containing school holidays data (no transformation applied).
    """
    response = requests.get(url, timeout=10)
    response.raise_for_status()
    data = response.json()

    return pd.DataFrame(data["results"])


def transform_school_holidays(df: pd.DataFrame) -> pd.DataFrame:
    """
    Clean and standardize school holidays DataFrame.

    - Rename columns to English
    - Convert date columns to datetime

    Parameters
    ----------
    df : pd.DataFrame
        Raw school holidays DataFrame.

    Returns
    -------
    pd.DataFrame
        Cleaned DataFrame with standardized column names and types.
    """
    df = df.rename(columns={
        "start_date": "start_date",
        "end_date": "end_date",
        "location": "location",
        "zones": "zones",
        "annee_scolaire": "school_year"
    })

    df["start_date"] = pd.to_datetime(df["start_date"])
    df["end_date"] = pd.to_datetime(df["end_date"])

    return df