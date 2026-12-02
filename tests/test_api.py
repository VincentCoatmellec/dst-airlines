from datetime import date
from unittest.mock import patch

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
        patch("mlflow.pyfunc.load_model"):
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
