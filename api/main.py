""" FastAPI app exposing the flight-delay model and the database. """
from datetime import date

import mlflow
import pandas as pd
from fastapi import FastAPI, Query
from mlflow import MlflowClient
from pydantic import BaseModel
from sqlalchemy import text

from ml.train import CHAMPION_ALIAS, MLFLOW_TRACKING_URI
from src.config.database import db

app = FastAPI(title="dst-airlines API")

mlflow.set_tracking_uri(MLFLOW_TRACKING_URI)


def load_champion_model(name: str):
    """ Loads the version of a model tagged with the "champion" alias in
    MLflow. Training registers new versions but never moves this alias,
    so a new version is only served once it has been promoted on purpose
    (see ml/set_champion.py). Returns (model, version). """
    version = MlflowClient().get_model_version_by_alias(name, CHAMPION_ALIAS).version
    return mlflow.pyfunc.load_model(f"models:/{name}@{CHAMPION_ALIAS}"), version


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
