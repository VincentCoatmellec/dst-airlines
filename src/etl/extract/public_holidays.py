import requests
import pandas as pd
from src.config.paths import RAW_DATA_DIR  
from src.etl.utils.file_utils import save_csv  

URL = "https://etalab.github.io/jours-feries-france-data/json/metropole.json"

def extract_public_holidays(file_name: str = "public_holidays.csv") -> pd.DataFrame:
    response = requests.get(URL, timeout=10)
    response.raise_for_status()
    data = response.json()

    df_public_holidays = pd.DataFrame([{"date": date, "nom": name} for date, name in data.items()])
    df_public_holidays["date"] = pd.to_datetime(df_public_holidays["date"])
    df_public_holidays["is_holiday"] = 1

    # Construire le chemin complet
    file_path = f"{RAW_DATA_DIR}/{file_name}"

    # Utiliser une fonction utilitaire pour sauvegarder
    save_csv(df_public_holidays, file_path)

    return df_public_holidays