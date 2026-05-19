from sqlalchemy import Column, String, Date, Integer, UniqueConstraint
from src.config.database import Base


class SchoolHolidays(Base):
    __tablename__ = "school_holidays"

    id = Column(Integer, primary_key=True, autoincrement=True)
    description = Column(String, nullable=False)
    population = Column(String, nullable=True)
    start_date = Column(Date, nullable=False)
    end_date = Column(Date, nullable=False)
    location = Column(String, nullable=True)
    zones = Column(String, nullable=True)
    school_year = Column(String, nullable=True)

    __table_args__ = (
        UniqueConstraint("description", "start_date", "end_date"),
    )

    def __repr__(self):
        return f"<SchoolHolidays(description={self.description}, start={self.start_date}, end={self.end_date})>"
