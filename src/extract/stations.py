""" Module for extracting and inserting station data into the database."""
import logging

from src.config.database import db
from src.models.stations import Station

logger = logging.getLogger(__name__)


class StationExtractor:
    CDG = {
        "id": "07157",
        "name": "Paris-Aeroport Charles De Gaulle",
        "lat": 49.0097,
        "lon": 2.5486,
        "elevation": 118,
        "timezone": "Europe/Paris"
    }

    def insert_station(self, station: dict) -> None:
        """Insert a station into the database.

        Args:
            station (dict): The station data to insert.
        """
        session = db.SessionLocal()
        try:
            exists = session.query(Station).filter_by(id=station["id"]).first()
            if not exists:
                session.add(Station(**station))
                session.commit()
                logger.info(f"Station {station['name']} inserted")
            else:
                logger.info(f"Station {station['name']} already exists")
        finally:
            session.close()
