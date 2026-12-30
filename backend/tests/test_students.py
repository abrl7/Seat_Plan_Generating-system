import pytest
from sqlalchemy import func, select
from test_permissions import a, admin_a, b  # noqa: F401  (fixtures)

from app.errors import ConflictError, NotFoundError
from app.models import Building, Faculty, Student
from app.services.test_data import create_test_data, remove_test_data


@pytest.fixture
def add(client):
    def add(section_id, roll_number, full_name="Ram Sharma", **data):
        return client.post(
            "/api/students",
            json={
                "section_id": section_id,
                "roll_number": roll_number,
                "full_name": full_name,
                **data,
            },
        )

    return add


def rolls(client, **params):
    response = client.get("/api/students", params=params)
    assert response.status_code == 200, response.text
    return [student["roll_number"] for student in response.json()["items"]]


def test_create_cleans_the_input(add, a):
    student = add(a["sections"], " 007-bce ", email="Ram@Example.com").json()
    assert student["roll_number"] == "007-BCE"
    assert student["email"] == "ram@example.com"
    assert student["is_active"] is True


@pytest.mark.parametrize("data", [{}, {"email": ""}, {"email": None}])
def test_email_is_optional(add, a, data):
    for roll in ("1", "2"):
        response = add(a["sections"], roll, **data)
        assert response.status_code == 201
        assert response.json()["email"] is None


@pytest.mark.parametrize(
    "data",
    [
        {"roll_number": ""},
        {"roll_number": "two words"},
        {"roll_number": "1" * 31},
        {"full_name": " "},
        {"email": "not an email"},
        {"is_active": False},
    ],
)
def test_invalid_students_are_refused(add, a, data):
    assert add(a["sections"], **{"roll_number": "1", **data}).status_code == 422


def test_roll_number_and_email_are_unique_across_faculties(add, a, b):
    add(a["sections"], "bce-1", email="ram@example.com")
    same_roll = add(b["sections"], "BCE-1")
    same_email = add(b["sections"], "2", email="RAM@example.com")
    assert same_roll.status_code == same_email.status_code == 409
    assert "roll number" in same_roll.json()["detail"]
    assert "email" in same_email.json()["detail"]


def test_update_changes_only_what_is_sent(client, add, a):
    student = add(a["sections"], "1", email="ram@example.com").json()
    url = f"/api/students/{student['id']}"
    assert client.patch(url, json={"is_active": False}).json() == {
        **student,
        "is_active": False,
    }
    assert client.patch(url, json={"email": ""}).json()["email"] is None
    for field in ("roll_number", "full_name", "section_id", "is_active"):
        assert client.patch(url, json={field: None}).status_code == 422


def test_search(client, add, a, b):
    add(a["sections"], "BCE-10", "Ram Bahadur Sharma")
    add(a["sections"], "BCE-11", "Sita Rai")
    add(b["sections"], "BBA_10", "Hari Sharma")
    assert rolls(client, search="ram sharma") == ["BCE-10"]
    assert rolls(client, search="SHARMA") == ["BBA_10", "BCE-10"]
    assert rolls(client, search="bce rai") == ["BCE-11"]
    # These two have a special meaning in SQL, but not in our search.
    assert rolls(client, search="_") == ["BBA_10"]
    assert rolls(client, search="%") == []
    assert rolls(client, section_id=b["sections"]) == ["BBA_10"]
    assert rolls(client, section_id=b["sections"], search="sita") == []


def test_list_says_where_a_student_belongs(client, add, a):
    add(a["sections"], "1")
    student = client.get("/api/students").json()["items"][0]
    assert student["course_code"] == "CA"
    assert (student["intake_year"], student["section_name"]) == (2023, "B")
    for key in ("faculty", "department", "course", "section"):
        assert student[f"{key}_id"] == a["faculties" if key == "faculty" else f"{key}s"]
    assert student["batch_id"] == a["batches"]


def test_pages(client, db, a):
    db.add_all(
        Student(section_id=a["sections"], roll_number=f"{n:03}", full_name="X")
        for n in range(1, 102)
    )
    db.commit()
    assert rolls(client) == [f"{n:03}" for n in range(1, 51)]
    assert rolls(client, page=3) == ["101"]
    # Beyond the end you get the last page.
    body = client.get("/api/students", params={"page": 99}).json()
    assert (body["page"], body["total"], len(body["items"])) == (3, 101, 1)
    assert client.get("/api/students", params={"page": 0}).status_code == 422
    empty = client.get("/api/students", params={"search": "nobody"}).json()
    assert (empty["page"], empty["total"], empty["items"]) == (1, 0, [])


def test_batch_and_section_with_students_cannot_be_deleted(client, add, a):
    student = add(a["sections"], "1").json()
    urls = [f"/api/sections/{a['sections']}", f"/api/batches/{a['batches']}"]
    for url in urls:
        assert client.delete(url).status_code == 409
    assert client.delete(f"/api/students/{student['id']}").status_code == 204
    for url in urls:
        assert client.delete(url).status_code == 204


def test_faculty_admin_stays_in_own_faculty(client, admin_a, add, a, b):  # noqa: F811
    own = add(a["sections"], "OWN").json()
    other = add(b["sections"], "OTHER").json()
    other_url = f"/api/students/{other['id']}"

    assert rolls(admin_a) == ["OWN"]
    assert admin_a.get("/api/students").json()["total"] == 1
    assert rolls(admin_a, search="other") == []
    assert rolls(admin_a, section_id=b["sections"]) == []
    assert admin_a.get(other_url).status_code == 404
    assert admin_a.patch(other_url, json={"full_name": "X"}).status_code == 404
    assert admin_a.delete(other_url).status_code == 404
    new = {"section_id": b["sections"], "roll_number": "N", "full_name": "N"}
    assert admin_a.post("/api/students", json=new).status_code == 404

    own_url = f"/api/students/{own['id']}"
    # Neither pushing a student out nor pulling one in.
    move_out = admin_a.patch(own_url, json={"section_id": b["sections"]})
    move_in = admin_a.patch(other_url, json={"section_id": a["sections"]})
    assert move_out.status_code == move_in.status_code == 404
    assert client.get(own_url).json() == own
    assert admin_a.patch(own_url, json={"full_name": "New"}).status_code == 200
    assert admin_a.delete(own_url).status_code == 204


def test_test_data_can_be_created_and_removed(client, db, add, a):
    add(a["sections"], "REAL")
    count, rooms = create_test_data(db)
    assert 1500 < count < 3000
    assert rooms == 12
    emails = db.scalars(select(Student.email).where(Student.email.is_not(None)))
    assert all(email.endswith("@example.com") for email in emails)
    with pytest.raises(ConflictError):
        create_test_data(db)

    assert remove_test_data(db) == (count, rooms)
    assert rolls(client) == ["REAL"]
    with pytest.raises(NotFoundError):
        remove_test_data(db)


def test_removing_test_data_never_takes_your_own_students(client, db, add):
    count, _ = create_test_data(db)
    section_id = db.scalar(select(Student.section_id).limit(1))
    # All test sessions share one connection. Without this commit, the rollback
    # below would also undo the student added here.
    db.commit()
    add(section_id, "MINE")
    with pytest.raises(ConflictError):
        remove_test_data(db)
    assert db.scalar(select(func.count()).select_from(Student)) == count + 1
    assert db.scalar(select(Faculty.id).where(Faculty.code == "TEST"))


def test_missing_test_rooms_are_added_without_touching_the_rest(client, db):
    count, rooms = create_test_data(db)
    building_id = db.scalar(select(Building.id).where(Building.code == "TEST"))
    db.commit()
    for room in client.get("/api/rooms").json():
        assert client.delete(f"/api/rooms/{room['id']}").status_code == 204
    assert client.delete(f"/api/buildings/{building_id}").status_code == 204

    assert create_test_data(db) == (0, rooms)
    assert db.scalar(select(func.count()).select_from(Student)) == count


def test_removing_test_data_never_takes_your_own_rooms(client, db):
    create_test_data(db)
    building_id = db.scalar(select(Building.id).where(Building.code == "TEST"))
    db.commit()
    room = {"building_id": building_id, "name": "MINE", "floor": 0}
    assert client.post("/api/rooms", json=room).status_code == 201
    with pytest.raises(ConflictError):
        remove_test_data(db)
    assert len(client.get("/api/rooms").json()) == 13
