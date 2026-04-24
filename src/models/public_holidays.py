from sqlalchemy import Column, String, Float, Integer, Date

from src.config.database import Base


class PublicHolidays(Base):
    __tablename__ = "public_holidays"

    id = Column(Integer, primary_key=True)
    date = Column(Date, nullable=False)
    name = Column(String, nullable=False)

    def __repr__(self):
        return f"<PublicHolidays(id={self.id}, date={self.date}, name={self.name})>"
