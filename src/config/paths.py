# This module defines the paths used in the project

from pathlib import Path

# Define the base directory of the project
BASE_DIR = Path(__file__).resolve().parent.parent.parent

# Define the data directories
DATA_DIR = BASE_DIR / "data"
RAW_DATA_DIR = DATA_DIR / "raw"
PROCESSED_DATA_DIR = DATA_DIR / "processed"

# Define the .env file path
ENV_FILE = BASE_DIR / "env" / ".env"


if __name__ == "__main__":
    print("Base Directory:", BASE_DIR)
    print("Data Directory:", DATA_DIR)
    print("Raw Data Directory:", RAW_DATA_DIR)
    print("Processed Data Directory:", PROCESSED_DATA_DIR)
