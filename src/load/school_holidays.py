import logging
from src.config.database import db
from src.models.school_holidays import SchoolHolidays

logger = logging.getLogger(__name__)


class SchoolHolidayLoader:
    """Load school holidays into database."""

    def insert_school_holidays(self, df):
        with db.get_session() as session:
            for _, row in df.iterrows():

                exists = (
                    session.query(SchoolHolidays)
                    .filter_by(
                        description=row["description"],
                        start_date=row["start_date"],
                        end_date=row["end_date"]
                    )
                    .first()
                )

                if not exists:
                    holiday = SchoolHolidays(
                        description=row.get("description"),
                        population=row.get("population"),
                        start_date=row["start_date"],
                        end_date=row["end_date"],
                        location=row.get("location"),
                        zones=row.get("zones"),
                        annee_scolaire=row.get("annee_scolaire")
                    )
                    session.add(holiday)
                else:
                    logger.info(
                        f"Holiday {row['description']} already exists"
                    )