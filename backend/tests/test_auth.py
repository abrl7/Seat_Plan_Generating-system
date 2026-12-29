from datetime import UTC, datetime, timedelta

import pytest
from conftest import PASSWORD
from sqlalchemy import update

from app.main import app
from app.models import LoginSession, User

PUBLIC = {
    ("GET", "/api/health"),
    ("POST", "/api/auth/login"),
    ("POST", "/api/auth/logout"),
}


def try_login(client, email="super@example.com", password=PASSWORD):
    return client.post("/api/auth/login", json={"email": email, "password": password})


def test_every_other_endpoint_needs_a_login(new_client):
    """Reads the endpoints from the app, so new ones are checked automatically."""
    checked = 0
    for path, methods in app.openapi()["paths"].items():
        for method in methods:
            if (method.upper(), path) in PUBLIC:
                continue
            url = path
            for name in ("faculty", "department", "course", "batch", "section", "user"):
                url = url.replace(f"{{{name}_id}}", "1")
            response = new_client().request(method, url, json={})
            assert response.status_code == 401, (method, path)
            checked += 1
    assert checked >= 31


def test_login_and_logout(super_admin, new_client):
    client = new_client()
    response = try_login(client, email="SUPER@example.com")
    assert response.status_code == 200
    assert "password_hash" not in response.json()
    cookie = response.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=lax" in cookie
    assert client.get("/api/auth/me").json()["email"] == "super@example.com"

    stolen = dict(client.cookies)
    assert client.post("/api/auth/logout").status_code == 204
    assert client.get("/api/auth/me").status_code == 401
    # The login is gone on the server too, not only in this browser.
    other = new_client()
    other.cookies.update(stolen)
    assert other.get("/api/auth/me").status_code == 401


def test_wrong_email_and_wrong_password_look_the_same(super_admin, new_client):
    wrong_password = try_login(new_client(), password="wrong password")
    wrong_email = try_login(new_client(), email="nobody@example.com")
    assert wrong_password.status_code == wrong_email.status_code == 401
    assert wrong_password.json() == wrong_email.json()


def test_five_wrong_passwords_lock_the_account(super_admin, new_client, db):
    for _ in range(5):
        assert try_login(new_client(), password="wrong password").status_code == 401
    assert try_login(new_client()).status_code == 401

    db.execute(update(User).values(locked_until=datetime.now(UTC)))
    db.commit()
    assert try_login(new_client()).status_code == 200


def test_a_correct_password_resets_the_count(super_admin, new_client):
    for _ in range(2):
        for _ in range(4):
            try_login(new_client(), password="wrong password")
        assert try_login(new_client()).status_code == 200


def test_login_ends_after_eight_hours(client, db):
    lifetime = db.query(LoginSession).one().expires_at - datetime.now(UTC)
    assert timedelta(hours=7, minutes=59) < lifetime <= timedelta(hours=8)

    db.execute(update(LoginSession).values(expires_at=datetime.now(UTC)))
    db.commit()
    assert client.get("/api/auth/me").status_code == 401


def test_change_password(client, log_in, new_client):
    other_browser = log_in("super@example.com")

    def change(current, new):
        return client.post(
            "/api/auth/password",
            json={"current_password": current, "new_password": new},
        ).status_code

    assert change("wrong password", "a brand new one") == 400
    assert change(PASSWORD, "short") == 422
    assert change(PASSWORD, PASSWORD) == 400
    assert change(PASSWORD, "a brand new one") == 204

    assert client.get("/api/auth/me").status_code == 200
    assert other_browser.get("/api/auth/me").status_code == 401
    assert try_login(new_client()).status_code == 401
    log_in("super@example.com", "a brand new one")


def test_requests_that_are_not_json_are_refused(client):
    """Other websites can only send forms and plain text, never JSON."""
    response = client.post(
        "/api/faculties",
        content='{"name": "X", "code": "X"}',
        headers={"Content-Type": "text/plain"},
    )
    assert response.status_code == 422


@pytest.mark.parametrize("token", ["", "made-up"])
def test_made_up_token_is_refused(new_client, token):
    client = new_client()
    client.cookies.set("session", token)
    assert client.get("/api/auth/me").status_code == 401
