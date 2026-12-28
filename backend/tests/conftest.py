"""Test setup. Tests use a separate database, so your real data is never touched."""

import os
from pathlib import Path

# Set before the app is imported. Environment variables override .env.
os.environ["DB_NAME"] = "seatplan_test"

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.database import engine, get_db
from app.main import app


@pytest.fixture(scope="session")
def migrated_database():
    """Create the tables with the real migrations, so those are tested too."""
    config = Config(Path(__file__).parent.parent / "alembic.ini")
    command.upgrade(config, "head")


@pytest.fixture
def client(migrated_database):
    """A client whose changes are all undone when the test ends."""
    with engine.connect() as connection:
        transaction = connection.begin()

        def get_test_db():
            # The app's commits only reach a savepoint inside our transaction.
            with Session(
                connection, join_transaction_mode="create_savepoint"
            ) as session:
                yield session

        app.dependency_overrides[get_db] = get_test_db
        yield TestClient(app)
        app.dependency_overrides.clear()
        transaction.rollback()
