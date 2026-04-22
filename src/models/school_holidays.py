from sqlalchemy import Column, String, Date, Integer
from src.config.database import Base


class SchoolHoliday(Base):
    __tablename__ = "school_holidays"

    id = Column(Integer, primary_key=True, autoincrement=True)

    description = Column(String, nullable=False)
    population = Column(String, nullable=True)
    start_date = Column(Date, nullable=False)
    end_date = Column(Date, nullable=False)
    location = Column(String, nullable=True)
    zones = Column(String, nullable=True)
    annee_scolaire = Column(String, nullable=True)

    def __repr__(self):
        return f"<SchoolHolidays(description={self.description}, start={self.start_date}, end={self.end_date})>"