""" Trains a model predicting delay duration in minutes, rather than just
delayed/not-delayed (see ml/train.py). Same approach: a few RandomForest
configs, logged to MLflow, only the best one (lowest MAE) registered.
"""
import mlflow
import mlflow.sklearn as mlflow_sklearn
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.metrics import mean_absolute_error, r2_score, root_mean_squared_error
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder

from ml.train import (
    CATEGORICAL_FEATURES,
    MLFLOW_TRACKING_URI,
    NUMERIC_FEATURES,
    load_features,
    time_split,
    train_until,
)

EXPERIMENT_NAME = "flight_delay_duration_prediction"

TARGET = "departure_delay_min"


# A few configs to compare, not an exhaustive search.
HYPERPARAMETER_CONFIGS = [
    {"n_estimators": 100, "max_depth": None},
    {"n_estimators": 200, "max_depth": 10},
    {"n_estimators": 50, "max_depth": 5},
]


def regression_metrics(y_true, y_pred) -> dict:
    """ Scores used both at training time and in ml/compare_models.py. """
    return {
        "mae_minutes": mean_absolute_error(y_true, y_pred),  # avg error, in minutes
        "rmse_minutes": root_mean_squared_error(y_true, y_pred),  # like MAE, penalizes big misses more
        "r2": r2_score(y_true, y_pred),  # 1 = perfect, 0 = no better than guessing the average
    }


def build_pipeline(n_estimators: int, max_depth: int | None) -> Pipeline:
    preprocessor = ColumnTransformer([
        ("categorical", OneHotEncoder(handle_unknown="ignore"), CATEGORICAL_FEATURES),
        ("numeric", SimpleImputer(strategy="median"), NUMERIC_FEATURES),
    ])
    return Pipeline([
        ("preprocessor", preprocessor),
        ("regressor", RandomForestRegressor(
            n_estimators=n_estimators, max_depth=max_depth, random_state=42
        )),
    ])


if __name__ == "__main__":
    df = load_features()
    # Cancelled/diverted flights have no delay duration to train on.
    df = df.dropna(subset=[TARGET])

    # Oldest days to learn, most recent days to evaluate (see time_split).
    train_df, test_df = time_split(df)
    X_train, y_train = train_df[CATEGORICAL_FEATURES + NUMERIC_FEATURES], train_df[TARGET]
    X_test, y_test = test_df[CATEGORICAL_FEATURES + NUMERIC_FEATURES], test_df[TARGET]

    mlflow.set_tracking_uri(MLFLOW_TRACKING_URI)
    mlflow.set_experiment(EXPERIMENT_NAME)

    results = []
    for params in HYPERPARAMETER_CONFIGS:
        pipeline = build_pipeline(**params)
        pipeline.fit(X_train, y_train)  # learns from the training rows
        y_pred = pipeline.predict(X_test)  # guesses on unseen rows
        results.append((params, pipeline, regression_metrics(y_test, y_pred)))

    # Lower MAE is better (opposite of f1 in ml/train.py).
    best_params, best_pipeline, best_metrics = min(results, key=lambda r: r[2]["mae_minutes"])

    for params, pipeline, metrics in results:
        is_best = params == best_params
        with mlflow.start_run():
            mlflow.log_param("model", "RandomForestRegressor")
            mlflow.log_params(params)
            mlflow.log_param("n_rows", len(df))
            mlflow.log_param("n_features", len(CATEGORICAL_FEATURES) + len(NUMERIC_FEATURES))
            mlflow.log_param("train_until", train_until(train_df))
            mlflow.log_metrics(metrics)
            mlflow_sklearn.log_model(
                pipeline, name="model",
                skops_trusted_types=["sklearn.tree._tree.Tree", "numpy.dtype"],
                registered_model_name="flight_delay_duration_regressor" if is_best else None,
            )

    print(f"Trained on {len(train_df)} flights up to {train_until(train_df)}, "
          f"tested on {len(test_df)} later flights")
    print(f"Best config: {best_params} -> {best_metrics}")
