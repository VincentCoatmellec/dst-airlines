import logging
import pandas as pd
from sqlalchemy.dialects.postgresql import insert as pg_insert

from src.config.database import db
from src.models.public_holidays import PublicHolidays

logging.basicConfig(level=logging.INFO,
                    format="%(asctime)s - %(levelname)s - %(message)s")

logger = logging.getLogger(__name__)


class PublicHolidayLoader:
    """
    Loader responsible for inserting public holidays into PostgreSQL.

    Uses ON CONFLICT DO NOTHING to avoid duplicates based on date.
    """

    def insert_public_holidays(self, df: pd.DataFrame) -> None:
        """
        Insert public holidays using PostgreSQL upsert logic.

        Parameters
        ----------
        df : pd.DataFrame
            Expected columns:
            - date (datetime)
            - nom (str)
            - is_holiday (int)
        """

        inserted = 0
        total = len(df)

        with db.get_session() as session:

            for _, row in df.iterrows():

                stmt = pg_insert(PublicHolidays).values(
                    date=row["date"],
                    nom=row["nom"],
                    is_holiday=row["is_holiday"]
                ).on_conflict_do_nothing(
                    index_elements=["date"]
                )

                result = session.execute(stmt)

                # rowcount = 1 si inséré, 0 si conflit
                if result.rowcount == 1:
                    inserted += 1

            session.commit()

        logger.info(
            f"Public holidays load completed: {inserted}/{total} rows inserted")
