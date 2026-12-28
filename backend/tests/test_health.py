"""These use a fake session, so they don't need a running database."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

from app.database import get_db
from app.main import app


class WorkingSession:
    def execute(self, statement):
        return None


class BrokenSession:
    def execute(self, statement):
        raise OperationalError("SELECT 1", {}, Exception("connection refused"))


@pytest.fixture
def fake_client():
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_reports_ok_when_database_answers(fake_client):
    app.dependency_overrides[get_db] = WorkingSession

    response = fake_client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {"api": "ok", "database": "ok"}


def test_reports_unavailable_when_database_is_down(fake_client):
    app.dependency_overrides[get_db] = BrokenSession

    response = fake_client.get("/api/health")

    assert response.status_code == 503
    assert response.json() == {"api": "ok", "database": "unavailable"}
