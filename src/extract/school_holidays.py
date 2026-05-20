import requests
import pandas as pd


def extract_school_holidays(url: str) -> pd.DataFrame:
    """
    Extract raw school holidays data from an API. 
    Supports pagination to retrieve all records.

    Parameters
    ----------
    url : str
        API endpoint returning school holidays data in JSON format.

    Returns
    -------
    pd.DataFrame
        Raw DataFrame containing school holidays data (no transformation applied).
    """
    all_records = []
    offset = 0
    limit = 100

    while True:
        paginated_url = f"{url}&limit={limit}&offset={offset}"
        response = requests.get(paginated_url, timeout=10)
        response.raise_for_status()
        data = response.json()

        records = [item["record"]["fields"] for item in data["records"]]
        all_records.extend(records)

        if offset + limit >= data["total_count"]:
            break

        offset += limit

    return pd.DataFrame(all_records)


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
    # Garde uniquement Paris (CDG)
    df = df[df["location"] == "Paris"].copy()

    df = df.rename(columns={
        "annee_scolaire": "school_year"
    })

    df["start_date"] = pd.to_datetime(df["start_date"])
    df["end_date"] = pd.to_datetime(df["end_date"])

    return df
