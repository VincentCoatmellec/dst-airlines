import json
import os


def save_json(data: dict, file_path: str) -> None:
    """Creates the directory and saves the JSON data to a file."""

    folder = os.path.dirname(file_path)
    if folder and not os.path.exists(folder):
        os.makedirs(folder)

    with open(file_path, "w") as f:
        json.dump(data, f, indent=4)
