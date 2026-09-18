import pandas as pd
import pytest
from sqlalchemy import select

from src.load.public_holidays import PublicHolidayLoader
from src.models.public_holidays import PublicHolidays
from src.config.database import db

pytestmark = pytest.mark.integration


def make_df():
    return pd.DataFrame([
        {"date": pd.Timestamp("2024-01-01"), "nom": "Jour de l'an", "is_holiday": 1},
        {"date": pd.Timestamp("2024-05-01"), "nom": "Fête du Travail", "is_holiday": 1},
    ])


def test_insert_public_holidays_persists_rows(clean_db):
    PublicHolidayLoader().insert_public_holidays(make_df())

    with db.get_session() as session:
        rows = session.execute(select(PublicHolidays)).scalars().all()
        noms = {row.nom for row in rows}

    assert len(rows) == 2
    assert noms == {"Jour de l'an", "Fête du Travail"}


def test_insert_public_holidays_is_idempotent_on_date(clean_db):
    loader = PublicHolidayLoader()
    loader.insert_public_holidays(make_df())
    loader.insert_public_holidays(make_df())

    with db.get_session() as session:
        rows = session.execute(select(PublicHolidays)).scalars().all()

    assert len(rows) == 2
