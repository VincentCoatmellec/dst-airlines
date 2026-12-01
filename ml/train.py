""" Trains a flight-delay classifier on features_ml. Tries a few
RandomForest configs, logs each to MLflow, registers only the best one.
"""
import os

import mlflow
import mlflow.sklearn as mlflow_sklearn
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.metrics import accuracy_score, f1_score, precision_score, recall_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder

from src.config.database import db

MLFLOW_TRACKING_URI = os.getenv("MLFLOW_TRACKING_URI", "http://localhost:5001")
EXPERIMENT_NAME = "flight_delay_prediction"
# The API serves the version carrying this alias, not the latest one.
CHAMPION_ALIAS = "champion"

TARGET = "is_delayed"

# Excludes identifiers, redundant columns, and departure_delay_min
# (leaks the target, since is_delayed is derived from it).
CATEGORICAL_FEATURES = ["haul", "origin", "destination", "aircraft_type_code", "service_type"]
NUMERIC_FEATURES = [
    "scheduled_hour", "day_of_week", "month", "year",
    "previous_flight_delay_min", "previous_flight_known",
    "temp", "rhum", "prcp", "wspd", "wpgt", "pres", "coco",
    "is_snow", "is_fog", "is_storm", "is_strong_wind", "is_heavy_rain",
    "is_public_holiday", "is_school_holiday", "school_holiday_duration",
    "has_disruption_event",
]


def load_features() -> pd.DataFrame:
    return pd.read_sql(
        f'SELECT * FROM "{db.config.schema}".features_ml', db.engine
    )


# A few configs to compare, not an exhaustive search.
HYPERPARAMETER_CONFIGS = [
    {"n_estimators": 100, "max_depth": None},
    {"n_estimators": 200, "max_depth": 10},
    {"n_estimators": 50, "max_depth": 5},
]


def classification_metrics(y_true, y_pred) -> dict:
    """ Scores used both at training time and in ml/compare_models.py. """
    return {
        "accuracy": accuracy_score(y_true, y_pred),
        "precision": precision_score(y_true, y_pred, zero_division=0),
        "recall": recall_score(y_true, y_pred, zero_division=0),
        "f1": f1_score(y_true, y_pred, zero_division=0),
    }


def build_pipeline(n_estimators: int, max_depth: int | None) -> Pipeline:
    # A pipeline chains preprocessing + model so both travel together as
    # one object (same steps applied at training and at prediction time).
    preprocessor = ColumnTransformer([
        # Turns each category (e.g. "CDG", "LHR") into 0/1 columns.
        ("categorical", OneHotEncoder(handle_unknown="ignore"), CATEGORICAL_FEATURES),
        # Fills missing numeric values (e.g. missing weather) with the median.
        ("numeric", SimpleImputer(strategy="median"), NUMERIC_FEATURES),
    ])
    return Pipeline([
        ("preprocessor", preprocessor),
        ("classifier", RandomForestClassifier(
            n_estimators=n_estimators, max_depth=max_depth, random_state=42
        )),
    ])


if __name__ == "__main__":
    df = load_features()
    # No target = upcoming, cancelled or unknown-delay flight: nothing to learn.
    df = df.dropna(subset=[TARGET])
    df[TARGET] = df[TARGET].astype(int)  # NaNs made it a float column

    # X = the inputs the model sees, y = what it's trying to predict.
    X = df[CATEGORICAL_FEATURES + NUMERIC_FEATURES]
    y = df[TARGET]

    # Split so the model is evaluated on rows it never trained on
    # (otherwise the score would be misleadingly optimistic).
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42, stratify=y
    )

    mlflow.set_tracking_uri(MLFLOW_TRACKING_URI)
    mlflow.set_experiment(EXPERIMENT_NAME)

    results = []
    for params in HYPERPARAMETER_CONFIGS:
        pipeline = build_pipeline(**params)
        pipeline.fit(X_train, y_train)  # learns from the training rows
        y_pred = pipeline.predict(X_test)  # guesses on unseen rows
        results.append((params, pipeline, classification_metrics(y_test, y_pred)))

    # Pick the config with the best f1 score among the ones we tried.
    best_params, best_pipeline, best_metrics = max(results, key=lambda r: r[2]["f1"])

    for params, pipeline, metrics in results:
        is_best = params == best_params
        # Everything inside this block gets grouped under one "run" in
        # the MLflow UI — one row per attempt, easy to compare later.
        with mlflow.start_run():
            mlflow.log_param("model", "RandomForestClassifier")
            mlflow.log_params(params)
            mlflow.log_param("n_rows", len(df))
            mlflow.log_param("n_features", len(CATEGORICAL_FEATURES) + len(NUMERIC_FEATURES))
            mlflow.log_metrics(metrics)
            mlflow_sklearn.log_model(
                pipeline, name="model",
                # skops blocks this tree type by default; safe, it's our own model.
                skops_trusted_types=["sklearn.tree._tree.Tree", "numpy.dtype"],
                # Only register the best config as a new version.
                registered_model_name="flight_delay_classifier" if is_best else None,
            )

    print(f"Best config: {best_params} -> {best_metrics}")
