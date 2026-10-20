""" Checks whether recent flight data differs from older data (data
drift), feature by feature. Reference = older than DRIFT_WINDOW_DAYS;
current = the last DRIFT_WINDOW_DAYS. Plain statistical tests (no drift
library) to keep this simple and explainable.
"""
from datetime import datetime, timedelta
from typing import cast

import mlflow
from scipy.stats import chi2_contingency, ks_2samp

from ml.train import CATEGORICAL_FEATURES, MLFLOW_TRACKING_URI, NUMERIC_FEATURES, load_features

EXPERIMENT_NAME = "data_drift_monitoring"

DRIFT_WINDOW_DAYS = 30
SIGNIFICANCE_LEVEL = 0.05


def check_numeric_drift(reference, current, feature: str) -> float:
    """ Kolmogorov-Smirnov test. Low p-value = the two distributions
    likely differ, i.e. the feature has drifted. """
    ref_values = reference[feature].dropna()
    cur_values = current[feature].dropna()
    if ref_values.empty or cur_values.empty:
        return float("nan")
    statistic, p_value = ks_2samp(ref_values, cur_values)
    return cast(float, p_value)


def check_categorical_drift(reference, current, feature: str) -> float:
    """ Chi-squared test: same idea, but for category frequencies. """
    ref_counts = reference[feature].value_counts()
    cur_counts = current[feature].value_counts()
    categories = ref_counts.index.union(cur_counts.index)
    table = [
        [ref_counts.get(c, 0) for c in categories],
        [cur_counts.get(c, 0) for c in categories],
    ]
    try:
        chi2_stat, p_value, degrees_of_freedom, expected_freq = chi2_contingency(table)
        return cast(float, p_value)
    except ValueError:
        return float("nan")


if __name__ == "__main__":
    df = load_features()
    cutoff = datetime.now().date() - timedelta(days=DRIFT_WINDOW_DAYS)
    reference = df[df["flight_schedule_date"] < cutoff]
    current = df[df["flight_schedule_date"] >= cutoff]

    print(f"Reference: {len(reference)} rows (before {cutoff}) | "
          f"Current: {len(current)} rows (since {cutoff})\n")

    # One p-value per feature, comparing reference vs current.
    p_values = {}
    for feature in NUMERIC_FEATURES:
        p_values[feature] = check_numeric_drift(reference, current, feature)
    for feature in CATEGORICAL_FEATURES:
        p_values[feature] = check_categorical_drift(reference, current, feature)

    # "p == p" filters out NaN (NaN is the only value never equal to itself).
    drifted_features = [f for f, p in p_values.items() if p == p and p < SIGNIFICANCE_LEVEL]

    for feature, p_value in p_values.items():
        flag = "DRIFT" if feature in drifted_features else "ok"
        print(f"[{flag}] {feature}: p={p_value:.4f}")

    mlflow.set_tracking_uri(MLFLOW_TRACKING_URI)
    mlflow.set_experiment(EXPERIMENT_NAME)

    # Keeps a history of drift checks over time in MLflow, same as the
    # training runs — lets you see later whether drift is getting worse.
    with mlflow.start_run():
        mlflow.log_param("drift_window_days", DRIFT_WINDOW_DAYS)
        mlflow.log_param("n_reference_rows", len(reference))
        mlflow.log_param("n_current_rows", len(current))
        mlflow.log_metrics({f"pvalue_{f}": p for f, p in p_values.items() if p == p})
        mlflow.log_metric("n_drifted_features", len(drifted_features))

    print(f"\n{len(drifted_features)} feature(s) drifted: {drifted_features}")
