import requests
import pandas as pd
from src.config.paths import RAW_DATA_DIR  
from src.etl.utils.file_utils import save_csv  

url = "https://data.education.gouv.fr/api/explore/v2.1/catalog/datasets/fr-en-calendrier-scolaire/records"

def extract_school_holidays(file_name: str = "school_holidays.csv") -> pd.DataFrame:
    """Récupère les vacances scolaires et les sauvegarde en CSV."""
    r = requests.get(url)
    r.raise_for_status()
    data = r.json()
    df_school_holidays = pd.DataFrame(data["results"])

    file_path = f"{RAW_DATA_DIR}/{file_name}"

    # Utiliser une fonction utilitaire pour sauvegarder
    save_csv(df_school_holidays, file_path)

    return df_school_holidays
