import pandas as pd
import pytest
from sqlalchemy import select

from src.load.school_holidays import SchoolHolidayLoader
from src.models.school_holidays import SchoolHolidays
from src.config.database import db

pytestmark = pytest.mark.integration


def make_df():
    return pd.DataFrame([
        {
            "description": "Vacances de Noël",
            "population": "-",
            "start_date": pd.Timestamp("2024-12-21"),
            "end_date": pd.Timestamp("2025-01-06"),
            "location": "Paris",
            "zones": "Zone A",
            "school_year": "2024-2025",
        },
        {
            "description": "Vacances d'été",
            "population": "Élèves",
            "start_date": pd.Timestamp("2025-07-05"),
            "end_date": pd.Timestamp("2025-09-01"),
            "location": "Paris",
            "zones": "Zone A",
            "school_year": "2024-2025",
        },
    ])


def test_insert_school_holidays_persists_rows(clean_db):
    SchoolHolidayLoader().insert_school_holidays(make_df())

    with db.get_session() as session:
        rows = session.execute(select(SchoolHolidays)).scalars().all()
        descriptions = {row.description for row in rows}

    assert len(rows) == 2
    assert descriptions == {"Vacances de Noël", "Vacances d'été"}


def test_insert_school_holidays_is_idempotent_on_unique_key(clean_db):
    loader = SchoolHolidayLoader()
    loader.insert_school_holidays(make_df())
    loader.insert_school_holidays(make_df())

    with db.get_session() as session:
        rows = session.execute(select(SchoolHolidays)).scalars().all()

    assert len(rows) == 2
