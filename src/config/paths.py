# config/paths.py
import os

# Chemins relatifs à la racine du projet
BASE_DIR = os.path.dirname(os.path.dirname(
    os.path.dirname(os.path.abspath(__file__))))

# Exemple de chemins
DATA_DIR = os.path.join(BASE_DIR, "data")
RAW_DATA_DIR = os.path.join(DATA_DIR, "raw")
PROCESSED_DATA_DIR = os.path.join(DATA_DIR, "processed")


if __name__ == "__main__":
    print("Base Directory:", BASE_DIR)
    print("Data Directory:", DATA_DIR)
    print("Raw Data Directory:", RAW_DATA_DIR)
    print("Processed Data Directory:", PROCESSED_DATA_DIR)
