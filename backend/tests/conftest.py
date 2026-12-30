"""Test setup. Tests use a separate database, so your real data is never touched."""

import os
from pathlib import Path

# Set before the app is imported. Environment variables override .env.
os.environ["DB_NAME"] = "seatplan_test"
os.environ["COOKIE_SECURE"] = "false"  # the test client uses plain HTTP

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.config import settings
from app.database import engine, get_db
from app.main import app
from app.models import Role
from app.services.users import create_user

PASSWORD = "correct horse battery"

# Whatever .env says, tests never use a real mail server.
settings.email_host = None
settings.demo_mode = False


@pytest.fixture(scope="session")
def migrated_database():
    """Create the tables with the real migrations, so those are tested too."""
    config = Config(Path(__file__).parent.parent / "alembic.ini")
    command.upgrade(config, "head")


@pytest.fixture
def connection(migrated_database):
    """A database connection whose changes are all undone when the test ends."""
    with engine.connect() as connection:
        transaction = connection.begin()
        yield connection
        transaction.rollback()


@pytest.fixture
def db(connection):
    # Commits only reach a savepoint inside the connection's transaction.
    with Session(connection, join_transaction_mode="create_savepoint") as session:
        yield session


@pytest.fixture
def new_client(connection):
    """Makes clients that aren't logged in. Each acts as a separate browser."""

    def get_test_db():
        with Session(connection, join_transaction_mode="create_savepoint") as session:
            yield session

    app.dependency_overrides[get_db] = get_test_db
    yield lambda: TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture
def log_in(new_client):
    def log_in(email, password=PASSWORD):
        client = new_client()
        response = client.post(
            "/api/auth/login", json={"email": email, "password": password}
        )
        assert response.status_code == 200, response.text
        return client

    return log_in


@pytest.fixture
def super_admin(db):
    return create_user(
        db,
        email="super@example.com",
        full_name="Super Admin",
        role=Role.SUPER_ADMIN,
        password=PASSWORD,
        must_change_password=False,
    )


@pytest.fixture
def client(super_admin, log_in):
    """A client logged in as a super admin."""
    return log_in("super@example.com")
