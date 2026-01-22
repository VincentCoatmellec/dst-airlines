from dotenv import load_dotenv
import os

load_dotenv()


class APIConfig:
    # ACCESS FOR API AIR FRANCE KLM DEVELOPER PORTAL
    API_AFDP_KEY = os.getenv("API_AFDP_KEY")
    API_AFDP_SECRET = os.getenv("API_AFDP_SECRET")

    # ACCESS FOR API WEATHER VIA RAPIDAPI
    APP_NAME = os.getenv("APP_NAME")
    RAPIDAPI_KEY = os.getenv("RAPIDAPI_KEY")
    RAPIDAPI_HOST = os.getenv("RAPIDAPI_HOST")
