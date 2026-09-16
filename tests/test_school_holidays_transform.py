import pandas as pd

from src.extract.school_holidays import transform_school_holidays


def make_raw_df(rows):
    return pd.DataFrame(rows)


def test_keeps_only_paris_rows():
    df = make_raw_df([
        {"description": "Vacances de Noël", "population": "-", "location": "Paris",
         "start_date": "2024-12-21", "end_date": "2025-01-06", "zones": "Zone A",
         "annee_scolaire": "2024-2025"},
        {"description": "Vacances de Noël", "population": "-", "location": "Lyon",
         "start_date": "2024-12-21", "end_date": "2025-01-06", "zones": "Zone A",
         "annee_scolaire": "2024-2025"},
    ])

    result = transform_school_holidays(df)

    assert list(result["location"]) == ["Paris"]


def test_excludes_enseignants_rows_to_avoid_duplicate_summer_rows():
    df = make_raw_df([
        {"description": "Vacances d'été", "population": "Élèves", "location": "Paris",
         "start_date": "2025-07-05", "end_date": "2025-09-01", "zones": "Zone A",
         "annee_scolaire": "2024-2025"},
        {"description": "Vacances d'été", "population": "Enseignants", "location": "Paris",
         "start_date": "2025-07-05", "end_date": "2025-08-29", "zones": "Zone A",
         "annee_scolaire": "2024-2025"},
    ])

    result = transform_school_holidays(df)

    assert len(result) == 1
    assert result.iloc[0]["population"] == "Élèves"


def test_renames_and_converts_dates():
    df = make_raw_df([
        {"description": "Vacances de la Toussaint", "population": "-", "location": "Paris",
         "start_date": "2024-10-19", "end_date": "2024-11-04", "zones": "Zone A",
         "annee_scolaire": "2024-2025"},
    ])

    result = transform_school_holidays(df)

    assert "school_year" in result.columns
    assert "annee_scolaire" not in result.columns
    assert result.iloc[0]["school_year"] == "2024-2025"
    assert pd.api.types.is_datetime64_any_dtype(result["start_date"])
    assert pd.api.types.is_datetime64_any_dtype(result["end_date"])
