from src.extract.public_holidays import extract_public_holidays
from src.extract.school_holidays import extract_school_holidays, transform_school_holidays
from src.load.public_holidays import PublicHolidayLoader
from src.load.school_holidays import SchoolHolidayLoader
from src.config.logging_config import setup_logging
from src.config.urls import URLS


if __name__ == "__main__":
    setup_logging()
    # Public holidays
    print("Loading public holidays...")
    df_public = extract_public_holidays(URLS["public_holidays"]["france"])
    PublicHolidayLoader().insert_public_holidays(df_public)

    # School holidays
    print("Loading school holidays...")
    df_school_raw = extract_school_holidays(URLS["school_holidays"]["france"])
    df_school = transform_school_holidays(df_school_raw)
    SchoolHolidayLoader().insert_school_holidays(df_school)
    print("Loading completed!")
