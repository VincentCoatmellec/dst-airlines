import os

os.environ["APP_ENV"] = "test"

import pytest
from sqlalchemy import text

from src.config.database import db, Base


@pytest.fixture(scope="session", autouse=True)
def test_schema():
    """ Creates the `test` schema and its tables once per test session, and
    drops the whole schema afterwards so every run starts from a clean,
    disposable state (never touching `dev` or `public`). """
    db.create_tables()
    yield
    with db.engine.begin() as connection:
        connection.execute(text('DROP SCHEMA IF EXISTS "test" CASCADE'))


@pytest.fixture
def clean_db():
    """ Truncates every table before an integration test runs, so tests
    stay independent of each other and of execution order. """
    schema = db.config.schema
    tables = ", ".join(
        f'"{schema}"."{table.name}"' for table in Base.metadata.sorted_tables)
    with db.engine.begin() as connection:
        connection.execute(
            text(f"TRUNCATE TABLE {tables} RESTART IDENTITY CASCADE"))
    yield
