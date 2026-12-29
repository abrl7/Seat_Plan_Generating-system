"""What a faculty admin can reach. Each test sets up two faculties, A and B."""

import pytest
from conftest import PASSWORD

from app.models import Role
from app.services.users import create_user

LEVELS = [
    "faculties",
    "departments",
    "courses",
    "batches",
    "sections",
    "buildings",
    "rooms",
]


def build_faculty(client, code):
    """Create one of everything and return the ids by level."""

    def create(path, **data):
        response = client.post(f"/api/{path}", json=data)
        assert response.status_code == 201, response.text
        return response.json()["id"]

    ids = {"faculties": create("faculties", name=code, code=code)}
    ids["departments"] = create(
        "departments", faculty_id=ids["faculties"], name="D", code="D"
    )
    ids["courses"] = create(
        "courses", department_id=ids["departments"], name="C", code=f"C{code}"
    )
    ids["batches"] = create("batches", course_id=ids["courses"], intake_year=2023)
    ids["sections"] = create("sections", batch_id=ids["batches"], name="B")
    ids["buildings"] = create(
        "buildings", faculty_id=ids["faculties"], name="B", code="B"
    )
    ids["rooms"] = create("rooms", building_id=ids["buildings"], name="101", floor=1)
    return ids


@pytest.fixture
def a(client):
    return build_faculty(client, "A")


@pytest.fixture
def b(client):
    return build_faculty(client, "B")


@pytest.fixture
def admin_a(db, a, b, log_in):
    create_user(
        db,
        email="a@example.com",
        full_name="Admin of A",
        role=Role.FACULTY_ADMIN,
        faculty_id=a["faculties"],
        password=PASSWORD,
        must_change_password=False,
    )
    return log_in("a@example.com")


@pytest.mark.parametrize("path", LEVELS)
def test_sees_only_own_faculty(admin_a, a, b, path):
    ids = {row["id"] for row in admin_a.get(f"/api/{path}").json()}
    assert a[path] in ids
    assert b[path] not in ids
    assert admin_a.get(f"/api/{path}/{a[path]}").status_code == 200
    assert admin_a.get(f"/api/{path}/{b[path]}").status_code == 404


def test_cannot_list_another_facultys_children(admin_a, b):
    response = admin_a.get("/api/departments", params={"faculty_id": b["faculties"]})
    assert response.json() == []


@pytest.mark.parametrize("path", LEVELS[1:])
def test_cannot_change_or_delete_in_another_faculty(admin_a, client, b, path):
    url = f"/api/{path}/{b[path]}"
    before = client.get(url).json()
    change = {"intake_year": 2000} if path == "batches" else {"name": "HACKED"}
    assert admin_a.patch(url, json=change).status_code == 404
    assert admin_a.delete(url).status_code == 404
    assert client.get(url).json() == before


@pytest.mark.parametrize(
    ("path", "parent", "link", "data"),
    [
        ("departments", "faculties", "faculty_id", {"name": "N", "code": "N"}),
        ("courses", "departments", "department_id", {"name": "N", "code": "N"}),
        ("batches", "courses", "course_id", {"intake_year": 2024}),
        ("sections", "batches", "batch_id", {"name": "N"}),
        ("buildings", "faculties", "faculty_id", {"name": "N", "code": "N"}),
        ("rooms", "buildings", "building_id", {"name": "N", "floor": 0}),
    ],
)
def test_can_add_edit_and_delete_only_in_own_faculty(
    admin_a, a, b, path, parent, link, data
):
    assert (
        admin_a.post(f"/api/{path}", json={link: b[parent], **data}).status_code == 404
    )

    created = admin_a.post(f"/api/{path}", json={link: a[parent], **data})
    assert created.status_code == 201
    url = f"/api/{path}/{created.json()['id']}"
    assert admin_a.patch(url, json=data).status_code == 200
    assert admin_a.delete(url).status_code == 204


def test_cannot_manage_faculties_or_accounts(admin_a, a):
    own = f"/api/faculties/{a['faculties']}"
    assert admin_a.post("/api/faculties", json={"name": "N", "code": "N"}).status_code == 403
    assert admin_a.patch(own, json={"name": "N"}).status_code == 403
    assert admin_a.delete(own).status_code == 403
    assert admin_a.get("/api/users").status_code == 403
    assert admin_a.patch("/api/users/1", json={"role": "super_admin"}).status_code == 403


def test_cannot_reach_a_layout_in_another_faculty(admin_a, a, b):
    empty = {"version": 0, "benches": []}
    own, other = (f"/api/rooms/{ids['rooms']}/layout" for ids in (a, b))
    assert admin_a.get(other).status_code == 404
    assert admin_a.put(other, json=empty).status_code == 404
    assert admin_a.put(own, json=empty).status_code == 200
