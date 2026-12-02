import os

os.environ["APP_ENV"] = "test"

import pytest
from sqlalchemy import text

from src.config.database import db, Base


def assert_test_schema():
    """ Safety lock: the fixtures below truncate and drop tables. Refuse to
    run unless the connection really targets the disposable `test` schema,
    so a changed APP_ENV line above can never wipe `prod` or `dev`. """
    if db.config.schema != "test":
        pytest.exit(
            f"Refusing to run tests against schema {db.config.schema!r}: "
            "tests may only touch the 'test' schema.",
            returncode=1,
        )


@pytest.fixture(scope="session", autouse=True)
def test_schema():
    """ Creates the `test` schema and its tables once per test session, and
    drops the whole schema afterwards so every run starts from a clean,
    disposable state (never touching `dev` or `public`). """
    assert_test_schema()
    db.create_tables()
    yield
    with db.engine.begin() as connection:
        connection.execute(text('DROP SCHEMA IF EXISTS "test" CASCADE'))


@pytest.fixture
def clean_db():
    """ Truncates every table before an integration test runs, so tests
    stay independent of each other and of execution order. """
    assert_test_schema()
    schema = db.config.schema
    tables = ", ".join(
        f'"{schema}"."{table.name}"' for table in Base.metadata.sorted_tables)
    with db.engine.begin() as connection:
        connection.execute(
            text(f"TRUNCATE TABLE {tables} RESTART IDENTITY CASCADE"))
    yield
