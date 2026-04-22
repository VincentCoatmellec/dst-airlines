import logging
from src.config.database import db
from src.models.public_holidays import PublicHolidays

logger = logging.getLogger(__name__)


class PublicHolidayLoader:
    """Load public holidays into database."""

    def insert_public_holidays(self, df):
        with db.get_session() as session:
            for _, row in df.iterrows():

                exists = (
                    session.query(PublicHolidays)
                    .filter_by(date=row["date"])
                    .first()
                )

                if not exists:
                    holiday = PublicHolidays(
                        date=row["date"],
                        nom=row["nom"],
                        is_holiday=row["is_holiday"]
                    )
                    session.add(holiday)
                else:
                    logger.info(f"Holiday {row['date']} already exists")