from datetime import date, datetime, timedelta
from unittest.mock import patch

import numpy as np
import pytest
from fastapi.testclient import TestClient

from src.config.database import db
from src.models.flights import RawFlights

# api/main.py loads the models from MLflow as soon as it is imported.
# In tests there is no MLflow server, so we import it while two fakes
# replace the real MLflow calls:
#   - MlflowClient: answers "which version is the champion?" -> "7"
#   - load_model: returns a fake model instead of downloading one
with patch("mlflow.MlflowClient") as FakeMlflowClient, \
        patch("mlflow.sklearn.load_model"):
    FakeMlflowClient.return_value.get_model_version_by_alias.return_value.version = "7"
    from api import main

# Sends requests to the app directly, without starting a real server.
client = TestClient(main.app)

# A valid request body for the /predict endpoints: every field the
# FlightFeatures model in api/main.py requires (optional ones left out).
VALID_FLIGHT = {
    "haul": "MC", "origin": "CDG", "destination": "NCE",
    "aircraft_type_code": "320", "service_type": "J",
    "scheduled_hour": 8, "day_of_week": 1, "month": 11, "year": 2026,
    "previous_flight_known": 0,
    "is_snow": 0, "is_fog": 0, "is_storm": 0, "is_strong_wind": 0, "is_heavy_rain": 0,
    "is_public_holiday": 0, "is_school_holiday": 0, "has_disruption_event": 0,
}


def test_health_returns_ok():
    response = client.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    # The API serves the version the (fake) MLflow named as champion.
    assert body["models"]["flight_delay_classifier"] == "7"


def test_predict_is_delayed_returns_true_when_model_says_1():
    # We decide what the fake model answers: [1] = "delayed".
    with patch.object(main, "delay_classifier") as fake_model:
        fake_model.predict.return_value = [1]
        response = client.post("/predict/is-delayed", json=VALID_FLIGHT)
    assert response.status_code == 200
    body = response.json()
    assert body["is_delayed"] is True


def test_predict_is_delayed_returns_false_when_model_says_0():
    # Without this test, an API always answering True would go unnoticed.
    with patch.object(main, "delay_classifier") as fake_model:
        fake_model.predict.return_value = [0]
        response = client.post("/predict/is-delayed", json=VALID_FLIGHT)
    assert response.status_code == 200
    assert response.json()["is_delayed"] is False


def test_predict_delay_minutes_returns_the_model_value_as_a_number():
    # Same idea as above, for the regressor: we choose its answer.
    with patch.object(main, "delay_regressor") as fake_model:
        fake_model.predict.return_value = [12.5]
        response = client.post("/predict/delay-minutes", json=VALID_FLIGHT)
    assert response.status_code == 200
    assert response.json()["predicted_delay_minutes"] == 12.5


def test_predict_rejects_a_flight_with_a_missing_field():
    # FastAPI checks the body against FlightFeatures before our code runs:
    # a required field is missing -> 422, and the model is never called.
    incomplete_flight = {k: v for k,
                         v in VALID_FLIGHT.items() if k != "destination"}
    with patch.object(main, "delay_classifier") as fake_model:
        response = client.post("/predict/is-delayed", json=incomplete_flight)
    assert response.status_code == 422
    fake_model.predict.assert_not_called()


@pytest.mark.integration
def test_flights_returns_only_the_flights_of_the_requested_date(clean_db):
    # Real database this time (the disposable "test" schema, see conftest):
    # we insert two flights on different days, then ask for one day.
    with db.get_session() as session:
        session.add(RawFlights(id="AF1-2026-11-02", flight_number=1,
                               flight_schedule_date=date(2026, 11, 2), destination="NCE"))
        session.add(RawFlights(id="AF2-2026-11-03", flight_number=2,
                               flight_schedule_date=date(2026, 11, 3), destination="LHR"))

    response = client.get("/flights", params={"flight_date": "2026-11-02"})

    assert response.status_code == 200
    flights = response.json()
    assert [f["id"] for f in flights] == ["AF1-2026-11-02"]


def test_flights_rejects_a_badly_formatted_date():
    # Not a YYYY-MM-DD date -> 422 before any database query.
    response = client.get("/flights", params={"flight_date": "02/11/2026"})
    assert response.status_code == 422


# --- /flights/upcoming and /predict/flight/{id} -----------------------
# These endpoints read features_ml, a table built by dbt (not by the
# tests' create_tables), so the database reads are replaced by fakes.

def test_upcoming_flights_asks_the_database_for_today_to_today_plus_days():
    with patch.object(main, "fetch_upcoming_flights", return_value=[{"id": "F1"}]) as fake_fetch:
        response = client.get("/flights/upcoming", params={"days": 2})
    assert response.status_code == 200
    assert response.json() == [{"id": "F1"}]
    # The fake remembers how it was called: check the date window.
    fake_fetch.assert_called_once_with(date.today(), date.today() + timedelta(days=2))


def test_upcoming_flights_refuses_more_days_than_the_database_holds():
    # Upcoming flights are only fetched 3 days ahead: asking for 10 is an error.
    response = client.get("/flights/upcoming", params={"days": 10})
    assert response.status_code == 422


# One features_ml row, as fetch_flight_features would return it.
UPCOMING_FLIGHT_ROW = {
    **VALID_FLIGHT,
    "id": "20261204+AF+1234", "flight_number": 1234,
    "scheduled_departure": datetime(2026, 12, 4, 14, 0),
    "weather_source": "forecast",
    # A real row has every column, some of them NULL in the database.
    "previous_flight_delay_min": 0, "school_holiday_duration": 0,
    "temp": None, "rhum": None, "prcp": None, "wspd": None,
    "wpgt": None, "pres": None, "coco": None,
    "departure_delay_min": None,  # upcoming: no real delay yet
}


def test_predict_flight_returns_probability_and_minutes():
    with patch.object(main, "fetch_flight_features", return_value=UPCOMING_FLIGHT_ROW), \
            patch.object(main, "delay_classifier") as fake_classifier, \
            patch.object(main, "delay_regressor") as fake_regressor:
        # predict_proba gives one row per flight: [P(on time), P(delayed)].
        fake_classifier.predict_proba.return_value = np.array([[0.3, 0.7]])
        fake_classifier.predict.return_value = [1]
        fake_regressor.predict.return_value = [21.37]
        response = client.get("/predict/flight/20261204+AF+1234")

    assert response.status_code == 200
    body = response.json()
    assert body["delay_probability"] == 0.7
    assert body["is_delayed"] is True
    assert body["predicted_delay_minutes"] == 21.4  # rounded to 1 decimal
    assert body["weather_source"] == "forecast"
    assert body["actual_delay_minutes"] is None


def test_predict_flight_unknown_id_returns_404_without_calling_the_models():
    with patch.object(main, "fetch_flight_features", return_value=None), \
            patch.object(main, "delay_classifier") as fake_classifier:
        response = client.get("/predict/flight/does-not-exist")
    assert response.status_code == 404
    fake_classifier.predict_proba.assert_not_called()
