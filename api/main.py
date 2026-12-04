""" FastAPI app exposing the flight-delay model and the database. """
from datetime import date, timedelta

import mlflow
import mlflow.sklearn
import pandas as pd
from fastapi import FastAPI, HTTPException, Query
from mlflow import MlflowClient
from pydantic import BaseModel
from sqlalchemy import text

from ml.train import CATEGORICAL_FEATURES, CHAMPION_ALIAS, MLFLOW_TRACKING_URI, NUMERIC_FEATURES
from src.config.database import db

app = FastAPI(title="dst-airlines API")

mlflow.set_tracking_uri(MLFLOW_TRACKING_URI)

# Same window as jobs/fetch_upcoming_flights.py: only these days have
# upcoming flights (and their weather forecast) in the database.
UPCOMING_WINDOW_DAYS = 3


def load_champion_model(name: str):
    """ Loads the version of a model tagged with the "champion" alias in
    MLflow. Training registers new versions but never moves this alias,
    so a new version is only served once it has been promoted on purpose
    (see ml/set_champion.py). Returns (model, version).

    Loaded as a scikit-learn pipeline rather than a generic MLflow model:
    the classifier then also offers predict_proba (a delay probability,
    not just yes/no). """
    version = MlflowClient().get_model_version_by_alias(name, CHAMPION_ALIAS).version
    return mlflow.sklearn.load_model(f"models:/{name}@{CHAMPION_ALIAS}"), version


# Loaded once, when the API starts — not on every request. Moving the
# alias therefore only takes effect after an API restart.
delay_classifier, classifier_version = load_champion_model("flight_delay_classifier")
delay_regressor, regressor_version = load_champion_model("flight_delay_duration_regressor")


class FlightFeatures(BaseModel):
    """ Everything the model needs for one prediction — same columns as
    CATEGORICAL_FEATURES + NUMERIC_FEATURES in ml/train.py. """
    haul: str
    origin: str
    destination: str
    aircraft_type_code: str
    service_type: str
    scheduled_hour: int
    day_of_week: int
    month: int
    year: int
    previous_flight_delay_min: float | None = None
    previous_flight_known: int
    temp: float | None = None
    rhum: float | None = None
    prcp: float | None = None
    wspd: float | None = None
    wpgt: float | None = None
    pres: float | None = None
    coco: int | None = None
    is_snow: int
    is_fog: int
    is_storm: int
    is_strong_wind: int
    is_heavy_rain: int
    is_public_holiday: int
    is_school_holiday: int
    school_holiday_duration: int | None = None
    has_disruption_event: int


def fetch_upcoming_flights(start: date, end: date) -> list[dict]:
    """ Flights scheduled between start and end (both included), soonest
    first. Kept apart from the endpoint so tests can replace it. """
    with db.get_session() as session:
        rows = session.execute(
            text(
                "SELECT id, flight_number, flight_schedule_date, scheduled_departure, destination "
                f'FROM "{db.config.schema}".features_ml '
                "WHERE flight_schedule_date BETWEEN :start AND :end "
                "ORDER BY scheduled_departure"
            ),
            {"start": start, "end": end},
        ).mappings().all()
    return [dict(row) for row in rows]


def fetch_flight_features(flight_id: str) -> dict | None:
    """ The features_ml row of one flight (None if unknown): everything
    the models need, computed exactly as for training. """
    with db.get_session() as session:
        row = session.execute(
            text(f'SELECT * FROM "{db.config.schema}".features_ml WHERE id = :flight_id'),
            {"flight_id": flight_id},
        ).mappings().first()
    return dict(row) if row else None


@app.get("/health")
def health() -> dict:
    # Shows which model versions are actually being served.
    return {
        "status": "ok",
        "models": {
            "flight_delay_classifier": classifier_version,
            "flight_delay_duration_regressor": regressor_version,
        },
    }


@app.get("/flights")
def get_flights(flight_date: date = Query(..., description="YYYY-MM-DD")) -> list[dict]:
    """ Returns every flight scheduled on the given date. """
    with db.get_session() as session:
        rows = session.execute(
            text(
                f'SELECT * FROM "{db.config.schema}".raw_flights '
                "WHERE flight_schedule_date = :flight_date"
            ),
            {"flight_date": flight_date},
        ).mappings().all()
    return [dict(row) for row in rows]


@app.get("/flights/upcoming")
def get_upcoming_flights(
    days: int = Query(UPCOMING_WINDOW_DAYS, ge=0, le=UPCOMING_WINDOW_DAYS,
                      description="today + this many days"),
) -> list[dict]:
    """ Flights from today to today + days, to choose one to predict. """
    today = date.today()
    return fetch_upcoming_flights(today, today + timedelta(days=days))


@app.get("/predict/flight/{flight_id}")
def predict_flight(flight_id: str) -> dict:
    """ Predicts the delay of a flight already in the database, from its
    id (see /flights/upcoming): no need to send its features. """
    flight = fetch_flight_features(flight_id)
    if flight is None:
        raise HTTPException(status_code=404, detail=f"Unknown flight: {flight_id}")

    row = pd.DataFrame([flight])[CATEGORICAL_FEATURES + NUMERIC_FEATURES]
    # Database NULLs come in as None: make them NaN so the models' imputer
    # fills them like at training time.
    row[NUMERIC_FEATURES] = row[NUMERIC_FEATURES].astype(float)

    # Column 1 = probability of class 1, "delayed".
    delay_probability = float(delay_classifier.predict_proba(row)[0, 1])
    return {
        "flight_id": flight_id,
        "flight_number": flight["flight_number"],
        "destination": flight["destination"],
        "scheduled_departure": flight["scheduled_departure"],
        # "forecast" for upcoming flights, "observed" once flown.
        "weather_source": flight["weather_source"],
        "delay_probability": round(delay_probability, 3),
        "is_delayed": bool(delay_classifier.predict(row)[0]),
        "predicted_delay_minutes": round(float(delay_regressor.predict(row)[0]), 1),
        # The real outcome, null until the flight has flown: handy to
        # show predictions next to reality in the demo.
        "actual_delay_minutes": flight["departure_delay_min"],
    }


@app.post("/predict/is-delayed")
def predict_is_delayed(features: FlightFeatures) -> dict:
    """ Predicts whether a flight will be delayed, given its features. """
    row = pd.DataFrame([features.model_dump()])
    prediction = delay_classifier.predict(row)
    return {"is_delayed": bool(prediction[0])}


@app.post("/predict/delay-minutes")
def predict_delay_minutes(features: FlightFeatures) -> dict:
    """ Predicts the delay duration in minutes, given the same features. """
    row = pd.DataFrame([features.model_dump()])
    prediction = delay_regressor.predict(row)
    return {"predicted_delay_minutes": float(prediction[0])}
