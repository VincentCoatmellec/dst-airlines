import os

from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker, DeclarativeBase
from contextlib import contextmanager

load_dotenv()

# Maps APP_ENV to the Postgres schema it targets. `prod` holds the real
# production data (written only by scheduled jobs running with
# APP_ENV=prod); `dev` is a safe-by-default copy for local work; `test` is
# created and dropped by the pytest suite.
SCHEMA_BY_ENV = {
    "prod": "prod",
    "dev": "dev",
    "test": "test",
}


class DatabaseConfig:
    POSTGRES_HOST = os.getenv("POSTGRES_HOST")
    POSTGRES_PORT = os.getenv("POSTGRES_PORT", 5432)
    POSTGRES_USER = os.getenv("POSTGRES_USER")
    POSTGRES_PASSWORD = os.getenv("POSTGRES_PASSWORD")
    POSTGRES_DB = os.getenv("POSTGRES_DB")
    try:
        APP_ENV = os.environ["APP_ENV"]
    except KeyError:
        raise RuntimeError(
            "APP_ENV is not set. Set it explicitly (e.g. APP_ENV=dev in your "
            ".env) — there is no default, so a missing prod config can't "
            "silently fall back to dev."
        )

    @property
    def schema(self) -> str:
        """ Resolves APP_ENV to the Postgres schema it targets. Raises if
        APP_ENV doesn't match a known environment, instead of silently
        falling back to a default schema. """
        try:
            return SCHEMA_BY_ENV[self.APP_ENV]
        except KeyError:
            raise ValueError(
                f"Unknown APP_ENV {self.APP_ENV!r}, expected one of {list(SCHEMA_BY_ENV)}"
            )

    @property
    def database_url(self) -> str:
        """ Builds the database URL from the configuration parameters.

        Returns:
            str: The database URL in the format:
                postgresql://<user>:<password>@<host>:<port>/<database>
        """
        return (
            f"postgresql://{self.POSTGRES_USER}:{self.POSTGRES_PASSWORD}"
            f"@{self.POSTGRES_HOST}:{self.POSTGRES_PORT}/{self.POSTGRES_DB}"
        )


class Database:
    def __init__(self):
        self.config = DatabaseConfig()
        self.engine = create_engine(self.config.database_url).execution_options(
            schema_translate_map={None: self.config.schema}
        )
        self.SessionLocal = sessionmaker(bind=self.engine)

    @contextmanager
    def get_session(self):
        """ Get a new database session.
        A yield-based context manager that provides a transactional 
        scope around a series of operations.

        Yields:
            _type_ : A SQLAlchemy session object that can be used to interact 
            with the database.
        """
        session = self.SessionLocal()
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    def create_tables(self):
        """Create all tables in the database based on the defined models.
        This method uses SQLAlchemy's metadata to create tables for all models
        that inherit from the Base class. It should be called once during the
        application setup to ensure that the database schema is created before
        any operations are performed.
        """
        with self.engine.begin() as connection:
            connection.execute(
                text(f'CREATE SCHEMA IF NOT EXISTS "{self.config.schema}"'))
        Base.metadata.create_all(self.engine)
        print("Tables created successfully!")


class Base(DeclarativeBase):
    """Base class for all SQLAlchemy models. 
    All models should inherit from this class to ensure 
    they are registered with the SQLAlchemy metadata.
    """
    pass


# Initialize the database instance
db = Database()
