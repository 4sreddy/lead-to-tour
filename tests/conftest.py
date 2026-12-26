"""Run tests in their own database, so they never touch your saved leads."""

import json
import os
from pathlib import Path

import psycopg
import pytest
from alembic import command
from alembic.config import Config
from dotenv import load_dotenv

load_dotenv()

TEST_DB = "leadtotour_test"

with psycopg.connect(
    host=os.environ.get("POSTGRES_HOST", "localhost"),
    port=os.environ.get("POSTGRES_PORT", "5432"),
    user=os.environ["POSTGRES_USER"],
    password=os.environ["POSTGRES_PASSWORD"],
    dbname=os.environ["POSTGRES_DB"],
    autocommit=True,
) as connection:
    found = connection.execute(
        "SELECT 1 FROM pg_database WHERE datname = %s", [TEST_DB]
    ).fetchone()
    if not found:
        connection.execute(f"CREATE DATABASE {TEST_DB}")

# This must happen before the app is imported, because it connects on import.
os.environ["POSTGRES_DB"] = TEST_DB
os.environ.pop("DATABASE_URL", None)


@pytest.fixture(scope="session", autouse=True)
def tables():
    command.upgrade(Config("alembic.ini"), "head")


@pytest.fixture(autouse=True)
def empty_tables(tables):
    from sqlalchemy import text

    from app.database import engine

    with engine.begin() as connection:
        connection.execute(text("TRUNCATE leads, webhook_events RESTART IDENTITY"))


@pytest.fixture
def payload():
    """A valid tour request: Monday January 11, 2027 at 2:00 PM."""
    return json.loads(Path("scripts/sample_event.json").read_text())
