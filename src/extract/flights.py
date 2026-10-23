""" Module of extracting flight data from Air France API for CDG airport."""
import logging
import json
import time
from datetime import datetime, timedelta

from sqlalchemy.dialects.postgresql import insert as pg_insert

from src.extract.base_extractor import BaseExtractor
from src.config.urls import URLS
from src.config.api import APIConfig
from src.config.database import db
from src.config.settings import Settings
from src.models.flights import RawFlights

logger = logging.getLogger(__name__)


class FlightsExtractor(BaseExtractor):
    """Extractor for fetching flight data from Air France API for CDG airport."""

    def __init__(self):
        super().__init__()
        self.headers = {
            "API-Key": APIConfig.API_AFDP_KEY,
            "Accept": "application/hal+json"
        }

    def fetch_historical(self, start_date: str, end_date: str) -> None:
        start = datetime.strptime(start_date, "%Y-%m-%d")
        end = datetime.strptime(end_date, "%Y-%m-%d")
        current = start

        while current <= end:
            date_str = current.strftime("%Y-%m-%d")
            logger.info(f"Fetching flights for {date_str}")
            self._fetch_and_insert(
                start_range=f"{date_str}T00:00:00.000Z",
                end_range=f"{date_str}T23:59:59.000Z"
            )
            time.sleep(1)
            current += timedelta(days=1)

    def fetch_daily(self) -> None:
        """Fetch flight data for yesterday and insert into PostgreSQL."""
        yesterday = (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d")
        logger.info(f"Fetching flights for yesterday : {yesterday}")
        self.fetch_historical(start_date=yesterday, end_date=yesterday)

    def _fetch_and_insert(self, start_range: str, end_range: str) -> None:
        """ Fetches every page for both roles (origin/destination), never
        letting one failed page abort the whole thing: a transient API
        error (e.g. a stray 500 on a single page) only loses that one
        page's ~100 flights instead of the entire day. We don't know how
        many pages exist until one request succeeds, so a failure before
        that just moves on to the next page number and keeps trying —
        only giving up once several pages in a row have failed without a
        single success (MAX_BLIND_ATTEMPTS). """
        MAX_BLIND_ATTEMPTS = 5
        total_inserted = 0

        for cdg_role in ["origin", "destination"]:
            page_number = 0
            total_pages = None
            blind_attempts = 0

            while total_pages is None or page_number < total_pages:
                params = {
                    "startRange": start_range,
                    "endRange": end_range,
                    cdg_role: Settings.ORIGIN,
                    "carrierCode": Settings.CARRIER_CODE,
                    "pageNumber": page_number,
                    "pageSize": 100
                }

                try:
                    data = self.fetch(URLS["air_france"]["flights_status"], params)
                except Exception as e:
                    logger.error(f"[{cdg_role}] page {page_number} failed ({e})")
                    if total_pages is None:
                        blind_attempts += 1
                        if blind_attempts >= MAX_BLIND_ATTEMPTS:
                            logger.error(
                                f"[{cdg_role}] {blind_attempts} pages failed in a row "
                                f"without a single success, giving up for this day.")
                            break
                    else:
                        logger.error(f"[{cdg_role}] skipping page {page_number}.")
                    page_number += 1
                    time.sleep(1)
                    continue

                flights = data.get("operationalFlights", [])
                page_info = data.get("page", {})
                total_pages = page_info.get("totalPages", 1)

                logger.info(
                    f"[{cdg_role}] {len(flights)} flights for page {page_number}")
                inserted = self._insert_records(flights)
                total_inserted += inserted

                page_number += 1
                time.sleep(1)

            time.sleep(1)

        logger.info(f"Total flights inserted : {total_inserted}")

    def _parse_flight(self, flight: dict) -> dict:
        """ Parse raw flight data from Air France API 
        into a structured format for database insertion.

        Args:
            flight (dict): Raw flight data from API

        Returns:
            dict: Structured flight data ready for database insertion
        """
        leg = flight.get("flightLegs", [{}])[0]
        departure_info = leg.get("departureInformation", {})
        arrival_info = leg.get("arrivalInformation", {})
        departure_times = departure_info.get("times", {})
        arrival_times = arrival_info.get("times", {})
        aircraft = leg.get("aircraft", {})
        irregularity = leg.get("irregularity", {})
        flight_relations = flight.get("flightRelations", {})

        return {
            "id": flight.get("id"),
            "flight_number": flight.get("flightNumber"),
            "flight_schedule_date": flight.get("flightScheduleDate"),
            "haul": flight.get("haul"),
            "operational_suffix": flight.get("operationalSuffix"),
            "service_type": leg.get("serviceType"),
            "scheduled_flight_duration": leg.get("scheduledFlightDuration"),

            "origin": flight.get("route", [None])[0],
            "destination": flight.get("route", [None])[-1],

            "aircraft_type_code": aircraft.get("typeCode"),
            "aircraft_registration": aircraft.get("registration"),
            "aircraft_owner": aircraft.get("ownerAirlineCode"),

            "scheduled_departure": departure_times.get("scheduled"),
            "actual_departure": departure_times.get("actual"),
            "actual_takeoff_time": departure_times.get("actualTakeOffTime"),
            "departure_slot_time": departure_times.get("departureSlotTime"),
            "target_off_block": departure_times.get("targetOffBlock"),
            "estimated_takeoff_time": departure_times.get("estimatedTakeOffTime"),

            "scheduled_arrival": arrival_times.get("scheduled"),
            "actual_arrival": arrival_times.get("actual"),
            "actual_touchdown_time": arrival_times.get("actualTouchDownTime"),

            "departure_delay": leg.get("departureDateTimeDifference"),
            "arrival_delay": leg.get("arrivalDateTimeDifference"),

            "cancelled": irregularity.get("cancelled"),
            "delay_code": json.dumps(irregularity.get("delayCode", [])),
            "delay_duration": json.dumps(irregularity.get("delayDuration", [])),
            "delay_reason_public": json.dumps(irregularity.get("delayReasonPublicLangTransl", [])),
            "diverted_from": irregularity.get("divertedFrom"),
            "diverted_to": irregularity.get("divertedTo"),

            "previous_flight_id": flight_relations.get("previousFlightData", {}).get("id"),
            "onward_flight_id": flight_relations.get("onwardFlightData", {}).get("id"),

            "flight_status_public": flight.get("flightStatusPublic"),
            "leg_status_public": leg.get("legStatusPublic"),
            "completion_percentage": leg.get("completionPercentage"),
        }

    def _insert_records(self, flights: list) -> int:
        """ Insert parsed flight records into PostgreSQL using upsert logic.

        Args:
            flights (list): List of raw flight data dictionaries from API

        Returns:
            int: Number of records inserted or updated
        """
        session = db.SessionLocal()
        inserted = 0

        try:
            for flight in flights:
                parsed = self._parse_flight(flight)

                if not parsed.get("id"):
                    continue

                stmt = pg_insert(RawFlights).values(**parsed).on_conflict_do_update(
                    index_elements=["id"],
                    set_={
                        "departure_delay": parsed["departure_delay"],
                        "arrival_delay": parsed["arrival_delay"],
                        "actual_departure": parsed["actual_departure"],
                        "actual_takeoff_time": parsed["actual_takeoff_time"],
                        "flight_status_public": parsed["flight_status_public"],
                        "leg_status_public": parsed["leg_status_public"],
                        "completion_percentage": parsed["completion_percentage"],
                        "cancelled": parsed["cancelled"],
                        "delay_code": parsed["delay_code"],
                        "delay_duration": parsed["delay_duration"],
                        "delay_reason_public": parsed["delay_reason_public"],
                        "diverted_from": parsed["diverted_from"],
                        "diverted_to": parsed["diverted_to"],
                        "aircraft_registration": parsed["aircraft_registration"],
                    }
                )

                session.execute(stmt)
                inserted += 1

            session.commit()
            logger.info(f"{inserted} records inserted/updated in database.")
            return inserted

        except Exception as e:
            session.rollback()
            logger.error(f"Error inserting records: {e}")
            raise
        finally:
            session.close()

    def extract(self) -> None:
        """ Main method to trigger the extraction process. Fetches flight data for yesterday."""
        self.fetch_daily()
