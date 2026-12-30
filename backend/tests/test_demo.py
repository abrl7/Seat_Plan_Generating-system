"""The public demo, and that it can never touch other data."""

from datetime import timedelta

import pytest
from pydantic import ValidationError
from sqlalchemy import func, select, update

from app import clock
from app.config import Settings, settings
from app.models import DemoState, ExamDay, Faculty, SeatPlan, Student, User
from app.services import demo


@pytest.fixture
def demo_mode(monkeypatch):
    monkeypatch.setattr(settings, "demo_mode", True)


def enter(client):
    return client.post("/api/demo/login")


def count(db, model):
    return db.scalar(select(func.count()).select_from(model))


def test_off_by_default(new_client, db):
    assert Settings(_env_file=None, db_password="x").demo_mode is False
    assert new_client().get("/api/demo").json() == {"is_demo": False}
    assert enter(new_client()).status_code == 404
    assert count(db, DemoState) == 0


def test_the_button_logs_in(new_client, demo_mode, db):
    client = new_client()
    assert client.get("/api/demo").json() == {"is_demo": True}
    response = enter(client)
    assert response.status_code == 200, response.text
    assert response.json()["role"] == "faculty_admin"
    assert "httponly" in response.headers["set-cookie"].lower()

    assert client.get("/api/students").json()["total"] > 1900
    assert client.get("/api/users").status_code == 403
    days = db.scalars(select(ExamDay).order_by(ExamDay.held_on)).all()
    todo, ready = (client.get(f"/api/exam-days/{day.id}/plan").json() for day in days)
    assert todo is None
    assert ready["published_at"] and ready["problems"]["never"] == 0


def test_the_account_is_shared(new_client, demo_mode):
    client = new_client()
    enter(client)
    passwords = {"current_password": "x", "new_password": "a brand new one"}
    response = client.post("/api/auth/password", json=passwords)
    assert response.status_code == 403 and "demo" in response.json()["detail"]


def test_reset_after_a_day(new_client, demo_mode, db):
    first = new_client()
    enter(first)
    db.execute(update(Student).values(full_name="Changed"))
    db.commit()
    enter(new_client())
    assert first.get("/api/auth/me").status_code == 200  # a second visitor changes nothing
    assert db.scalar(select(Student.full_name).limit(1)) == "Changed"

    db.execute(update(DemoState).values(reset_at=clock.now() - timedelta(hours=25)))
    db.commit()
    assert enter(new_client()).status_code == 200
    assert db.scalar(select(func.count()).where(Student.full_name == "Changed")) == 0
    assert (count(db, User), count(db, SeatPlan)) == (1, 1)
    assert db.scalar(select(func.min(ExamDay.id))) == 1
    assert first.get("/api/auth/me").status_code == 401


def test_unfinished_reset_starts_again(demo_mode, db, monkeypatch):
    def fail(*args):
        raise RuntimeError("stopped")

    with monkeypatch.context() as patch:
        patch.setattr(demo.plan_changes, "publish", fail)
        with pytest.raises(RuntimeError):
            demo.prepare(db)
    db.rollback()
    assert demo.prepare(db) is True
    assert demo.prepare(db) is False
    assert count(db, Faculty) == 1


def test_never_deletes_other_data(super_admin, demo_mode, db):
    """Someone turns on DEMO_MODE by mistake, where real data is stored."""
    with pytest.raises(demo.NotADemoError, match="already has data"):
        demo.prepare(db)
    with pytest.raises(demo.NotADemoError):
        demo._delete_everything(db)
    assert count(db, User) == 1 and count(db, DemoState) == 0


def test_a_demo_sends_no_emails():
    with pytest.raises(ValidationError, match="must not send emails"):
        Settings(_env_file=None, db_password="x", demo_mode=True, email_host="smtp.example.com")
