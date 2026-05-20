import logging
import pandas as pd
from sqlalchemy.dialects.postgresql import insert as pg_insert

from src.config.database import db
from src.models.school_holidays import SchoolHolidays

logging.basicConfig(level=logging.INFO,
                    format="%(asctime)s - %(levelname)s - %(message)s")

logger = logging.getLogger(__name__)


class SchoolHolidayLoader:
    """
    Loader responsible for inserting school holidays into PostgreSQL.

    Uses ON CONFLICT DO NOTHING to avoid duplicates based on:
    (description, start_date, end_date)
    """

    def insert_school_holidays(self, df: pd.DataFrame) -> None:
        """
        Insert school holidays using PostgreSQL upsert logic.

        Parameters
        ----------
        df : pd.DataFrame
            Expected columns:
            - description (str)
            - population (str)
            - start_date (datetime)
            - end_date (datetime)
            - location (str)
            - zones (str)
            - school_year (str)
        """

        inserted = 0
        total = len(df)

        with db.get_session() as session:

            for _, row in df.iterrows():

                stmt = pg_insert(SchoolHolidays).values(
                    description=row.get("description"),
                    population=row.get("population"),
                    start_date=row["start_date"],
                    end_date=row["end_date"],
                    location=row.get("location"),
                    zones=row.get("zones"),
                    school_year=row.get("school_year")
                ).on_conflict_do_nothing(
                    index_elements=["description", "start_date", "end_date"]
                )

                result = session.execute(stmt)

                if result.rowcount == 1:
                    inserted += 1

            session.commit()

        logger.info(
            f"School holidays load completed: {inserted}/{total} rows inserted")
