from sqlalchemy import Column, String, Integer, DateTime, Date
from src.config.database import Base


class RawFlights(Base):
    __tablename__ = "raw_flights"

    # Identifiant
    id = Column(String, primary_key=True)
    flight_number = Column(Integer, nullable=True)
    flight_schedule_date = Column(Date, nullable=True)
    haul = Column(String, nullable=True)
    operational_suffix = Column(String, nullable=True)
    service_type = Column(String, nullable=True)
    scheduled_flight_duration = Column(String, nullable=True)

    # Route
    origin = Column(String, nullable=True)
    destination = Column(String, nullable=True)

    # Avion
    aircraft_type_code = Column(String, nullable=True)
    aircraft_registration = Column(String, nullable=True)
    aircraft_owner = Column(String, nullable=True)

    # Horaires départ
    scheduled_departure = Column(DateTime, nullable=True)
    actual_departure = Column(DateTime, nullable=True)
    actual_takeoff_time = Column(DateTime, nullable=True)
    departure_slot_time = Column(DateTime, nullable=True)
    target_off_block = Column(DateTime, nullable=True)
    estimated_takeoff_time = Column(DateTime, nullable=True)

    # Horaires arrivée
    scheduled_arrival = Column(DateTime, nullable=True)
    actual_arrival = Column(DateTime, nullable=True)
    actual_touchdown_time = Column(DateTime, nullable=True)

    # Retards
    departure_delay = Column(String, nullable=True)
    arrival_delay = Column(String, nullable=True)

    # Irrégularités
    cancelled = Column(String, nullable=True)
    delay_code = Column(String, nullable=True)
    delay_duration = Column(String, nullable=True)
    delay_reason_public = Column(String, nullable=True)
    diverted_from = Column(String, nullable=True)
    diverted_to = Column(String, nullable=True)

    # Rotation
    previous_flight_id = Column(String, nullable=True)
    onward_flight_id = Column(String, nullable=True)

    # Statut
    flight_status_public = Column(String, nullable=True)
    leg_status_public = Column(String, nullable=True)
    completion_percentage = Column(String, nullable=True)

    def __repr__(self):
        return f"<RawFlight(id={self.id}, flight_number={self.flight_number}, date={self.flight_schedule_date})>"
