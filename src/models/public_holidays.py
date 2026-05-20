from sqlalchemy import Column, String, Integer, Date

from src.config.database import Base


class PublicHolidays(Base):
    __tablename__ = "public_holidays"

    id = Column(Integer, primary_key=True)
    date = Column(Date, nullable=False, unique=True)
    nom = Column(String, nullable=False)
    is_holiday = Column(Integer, nullable=False)

    def __repr__(self):
        return f"<PublicHolidays(id={self.id}, date={self.date}, nom={self.nom}, is_holiday={self.is_holiday})>"
