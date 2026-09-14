# API configuration module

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

    # ACCESS FOR EVENT REGISTRY (contextual events)
    EVENT_REGISTRY_API_KEY = os.getenv("EVENT_REGISTRY_API_KEY")

    @classmethod
    def validate(cls) -> None:
        """ Verify that all required variables are set.

        Raises:
            ValueError: If any required variable is missing.
        """
        missing = [k for k, v in vars(cls).items()
                   if not k.startswith("_") and v is None]
        if missing:
            raise ValueError(f"Missing variables : {missing}")


if __name__ == "__main__":
    try:
        APIConfig.validate()
        print("All required variables are set.")
    except ValueError as e:
        print(e)
