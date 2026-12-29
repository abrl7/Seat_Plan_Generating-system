import pytest
from sqlalchemy.exc import IntegrityError

from app.models import Role, User

TEMPORARY = "temporary password"


@pytest.fixture
def faculty(client):
    return client.post("/api/faculties", json={"name": "Eng", "code": "ENG"}).json()


def new_admin(**changes):
    return {
        "email": "ram@example.com",
        "full_name": "Ram",
        "role": "faculty_admin",
        "temporary_password": TEMPORARY,
    } | changes


@pytest.fixture
def ram(client, faculty):
    response = client.post("/api/users", json=new_admin(faculty_id=faculty["id"]))
    assert response.status_code == 201, response.text
    return response.json()


def test_temporary_password_must_be_changed_first(ram, log_in):
    ram_client = log_in("ram@example.com", TEMPORARY)
    assert ram_client.get("/api/auth/me").json()["must_change_password"] is True
    assert ram_client.get("/api/faculties").status_code == 403

    ram_client.post(
        "/api/auth/password",
        json={"current_password": TEMPORARY, "new_password": "rams own password"},
    )
    assert ram_client.get("/api/faculties").status_code == 200


def test_role_and_faculty_must_match(client, faculty):
    no_faculty = client.post("/api/users", json=new_admin())
    assert no_faculty.status_code == 400
    super_with_faculty = client.post(
        "/api/users", json=new_admin(role="super_admin", faculty_id=faculty["id"])
    )
    assert super_with_faculty.status_code == 400
    missing = client.post("/api/users", json=new_admin(faculty_id=999999))
    assert missing.status_code == 404


def test_database_also_checks_role_and_faculty(db):
    db.add(
        User(email="x@x.com", full_name="X", password_hash="x", role=Role.FACULTY_ADMIN)
    )
    with pytest.raises(IntegrityError, match="faculty_matches_role"):
        db.commit()


def test_duplicate_email_is_refused_whatever_its_case(client, ram):
    response = client.post(
        "/api/users",
        json=new_admin(email="RAM@example.com", faculty_id=ram["faculty_id"]),
    )
    assert response.status_code == 409


def test_deactivating_logs_out_and_blocks_login(client, ram, log_in, new_client):
    ram_client = log_in("ram@example.com", TEMPORARY)
    client.patch(f"/api/users/{ram['id']}", json={"is_active": False})

    assert ram_client.get("/api/auth/me").status_code == 401
    response = new_client().post(
        "/api/auth/login", json={"email": "ram@example.com", "password": TEMPORARY}
    )
    assert response.status_code == 401


def test_changing_role_updates_faculty(client, ram):
    url = f"/api/users/{ram['id']}"
    promoted = client.patch(url, json={"role": "super_admin"}).json()
    assert (promoted["role"], promoted["faculty_id"]) == ("super_admin", None)
    assert client.patch(url, json={"role": "faculty_admin"}).status_code == 400

    demoted = client.patch(
        url, json={"role": "faculty_admin", "faculty_id": ram["faculty_id"]}
    )
    assert demoted.status_code == 200


def test_last_active_super_admin_is_protected(client, super_admin, ram):
    url = f"/api/users/{super_admin.id}"
    demote = {"role": "faculty_admin", "faculty_id": ram["faculty_id"]}
    assert client.patch(url, json={"is_active": False}).status_code == 409
    assert client.patch(url, json=demote).status_code == 409
    assert client.patch(url, json={"full_name": "New Name"}).status_code == 200

    client.patch(f"/api/users/{ram['id']}", json={"role": "super_admin"})
    assert client.patch(url, json={"is_active": False}).status_code == 200


def test_reset_password(client, ram, log_in):
    old_login = log_in("ram@example.com", TEMPORARY)
    response = client.post(
        f"/api/users/{ram['id']}/reset-password",
        json={"temporary_password": "another temporary"},
    )
    assert response.json()["must_change_password"] is True
    assert old_login.get("/api/auth/me").status_code == 401
    log_in("ram@example.com", "another temporary")


def test_faculty_with_admins_cannot_be_deleted(client, ram):
    response = client.delete(f"/api/faculties/{ram['faculty_id']}")
    assert response.status_code == 409
