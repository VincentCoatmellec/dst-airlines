""" Points the "champion" alias of a registered model at a given version.
The API serves whatever version carries this alias.

Usage:
    python -m ml.set_champion flight_delay_classifier 2

Restart the API afterwards: it only loads the models at startup.
"""
import argparse

from mlflow import MlflowClient

from ml.train import CHAMPION_ALIAS, MLFLOW_TRACKING_URI

if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("model_name", help="e.g. flight_delay_classifier")
    parser.add_argument("version", help="registered version number, e.g. 2")
    args = parser.parse_args()

    client = MlflowClient(tracking_uri=MLFLOW_TRACKING_URI)
    client.set_registered_model_alias(args.model_name, CHAMPION_ALIAS, args.version)
    print(f"{args.model_name}@{CHAMPION_ALIAS} -> version {args.version}")
