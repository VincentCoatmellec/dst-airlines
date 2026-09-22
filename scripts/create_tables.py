""" Creates any tables that don't exist yet in the current schema, based
on every model under src/models/. Safe to run repeatedly — only creates
what's missing, existing tables and data are untouched. Run this after
deploying new code that adds a model.
"""
from src.config.database import db
from src.config.logging_config import setup_logging
import src.models  # noqa: F401 — registers every model on Base.metadata

if __name__ == "__main__":
    setup_logging()
    db.create_tables()
