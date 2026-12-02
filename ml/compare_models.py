""" Champion vs challenger: scores two registered versions of a model on
the SAME flights, flights that neither version saw during training, and
promotes the challenger (moves the "champion" alias) only if it wins.

Why not just compare the metrics logged at training time? Each version
was scored on its own test set, drawn from the data available at the
time. Different test sets = scores that can't be compared fairly.

Evaluation window:
- starts the day after the last flight day either version learned from
  (its "train_until" param, or its registration day for older versions
  that didn't log it), so neither model has seen those flights;
- ends at the daily_flights watermark, the last day whose real delays
  have been fetched. Later flights are upcoming: no outcome yet.

Caveat: the window can overlap the days ml/train.py used to pick the
newest version's config among a few. A slight advantage for it, small
with only a handful of configs.

Usage:
    python -m ml.compare_models flight_delay_classifier
    python -m ml.compare_models flight_delay_classifier --challenger 1
    python -m ml.compare_models flight_delay_classifier --promote

Without --promote the script only reports (dry run). After a promotion,
restart the API: it only loads the models at startup.
"""
import argparse
from datetime import date, datetime

import mlflow
import pandas as pd
from mlflow import MlflowClient

from ml.train import (
    CATEGORICAL_FEATURES,
    CHAMPION_ALIAS,
    MLFLOW_TRACKING_URI,
    NUMERIC_FEATURES,
    classification_metrics,
    load_features,
)
from ml.train_regression import regression_metrics
from src.utils.watermarks import get_watermark

EXPERIMENT_NAME = "model_comparison"

# Below this many flights, a difference between two models is mostly luck.
MIN_EVAL_ROWS = 200

# For each model: what it predicts, how to score it, and which score decides.
MODELS = {
    "flight_delay_classifier": {
        "target": "is_delayed",
        "metrics": classification_metrics,
        "decisive_metric": "f1",
        "higher_is_better": True,
    },
    "flight_delay_duration_regressor": {
        "target": "departure_delay_min",
        "metrics": regression_metrics,
        "decisive_metric": "mae_minutes",
        "higher_is_better": False,
    },
}


def trained_until(client: MlflowClient, name: str, version: str) -> date:
    """ Last flight day a version learned from. Recent versions log it as
    the "train_until" run param (ml/train.py keeps the latest days aside
    for testing). Older versions don't: fall back to the day they were
    registered, since they could have learned from anything before it. """
    model_version = client.get_model_version(name, version)
    logged = client.get_run(model_version.run_id).data.params.get("train_until")
    if logged:
        return date.fromisoformat(logged)
    return datetime.fromtimestamp(model_version.creation_timestamp / 1000).date()


def load_eval_set(target: str, after: date, until: date) -> pd.DataFrame:
    df = load_features()
    df["flight_schedule_date"] = pd.to_datetime(df["flight_schedule_date"]).dt.date
    in_window = (df["flight_schedule_date"] > after) & (df["flight_schedule_date"] <= until)
    return df[in_window].dropna(subset=[target])


def score(name: str, version: str, df: pd.DataFrame, config: dict) -> dict:
    model = mlflow.pyfunc.load_model(f"models:/{name}/{version}")
    y_pred = model.predict(df[CATEGORICAL_FEATURES + NUMERIC_FEATURES])
    return config["metrics"](df[config["target"]], y_pred)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("model_name", choices=MODELS.keys())
    parser.add_argument(
        "--challenger",
        help="version to test against the champion (default: the latest registered one)",
    )
    parser.add_argument(
        "--promote", action="store_true",
        help="move the champion alias to the challenger if it wins",
    )
    args = parser.parse_args()
    name, config = args.model_name, MODELS[args.model_name]

    mlflow.set_tracking_uri(MLFLOW_TRACKING_URI)
    client = MlflowClient()

    champion = client.get_model_version_by_alias(name, CHAMPION_ALIAS).version
    challenger = args.challenger or max(
        (v.version for v in client.search_model_versions(f"name='{name}'")), key=int
    )
    if challenger == champion:
        raise SystemExit(f"v{challenger} is already the champion: nothing to compare.")

    eval_start = max(
        trained_until(client, name, champion), trained_until(client, name, challenger)
    )
    eval_end = get_watermark("daily_flights")
    if eval_end is None:
        raise SystemExit("No daily_flights watermark: can't tell which flights have real outcomes.")

    df = load_eval_set(config["target"], after=eval_start, until=eval_end)
    print(f"{name}: champion v{champion} vs challenger v{challenger}")
    print(f"Evaluated on {len(df)} flights from {eval_start} (excluded) to {eval_end}")
    if len(df) < MIN_EVAL_ROWS:
        raise SystemExit(
            f"Only {len(df)} unseen flights (< {MIN_EVAL_ROWS}): too few to decide. "
            "Wait for more days of data."
        )

    champion_metrics = score(name, champion, df, config)
    challenger_metrics = score(name, challenger, df, config)

    key = config["decisive_metric"]
    if config["higher_is_better"]:
        challenger_wins = challenger_metrics[key] > champion_metrics[key]
    else:
        challenger_wins = challenger_metrics[key] < champion_metrics[key]

    for metric in champion_metrics:
        marker = "  <- decides" if metric == key else ""
        print(f"  {metric:>13}: champion {champion_metrics[metric]:.3f}"
              f" | challenger {challenger_metrics[metric]:.3f}{marker}")
    print(f"Winner: {'challenger' if challenger_wins else 'champion'}")

    # Keep a trace of every comparison in MLflow, promoted or not.
    mlflow.set_experiment(EXPERIMENT_NAME)
    with mlflow.start_run(run_name=f"{name} v{champion} vs v{challenger}"):
        mlflow.log_params({
            "model_name": name,
            "champion_version": champion,
            "challenger_version": challenger,
            "eval_start_excluded": eval_start,
            "eval_end": eval_end,
            "n_rows": len(df),
        })
        mlflow.log_metrics({f"champion_{m}": v for m, v in champion_metrics.items()})
        mlflow.log_metrics({f"challenger_{m}": v for m, v in challenger_metrics.items()})
        mlflow.set_tag("winner", "challenger" if challenger_wins else "champion")
        mlflow.set_tag("promoted", str(challenger_wins and args.promote))

    if challenger_wins and args.promote:
        client.set_registered_model_alias(name, CHAMPION_ALIAS, challenger)
        print(f"Promoted: {name}@{CHAMPION_ALIAS} -> v{challenger}. Restart the API to serve it.")
    elif challenger_wins:
        print("Dry run: re-run with --promote to make the challenger the champion.")
