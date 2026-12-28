import pytest


def create(client, path, **data):
    response = client.post(f"/api/{path}", json=data)
    assert response.status_code == 201, response.text
    return response.json()


@pytest.fixture
def faculty(client):
    return create(client, "faculties", name="School of Engineering", code="SOE")


@pytest.fixture
def department(client, faculty):
    return create(
        client, "departments", faculty_id=faculty["id"], name="Computing", code="COM"
    )


@pytest.fixture
def course(client, department):
    return create(
        client, "courses", department_id=department["id"], name="BE Computer", code="BCE"
    )


@pytest.fixture
def batch(client, course):
    return create(client, "batches", course_id=course["id"], intake_year=2023)


def sections_of(client, batch):
    return client.get("/api/sections", params={"batch_id": batch["id"]}).json()


def test_create_cleans_up_text(client):
    faculty = create(client, "faculties", name="  School of Business ", code="sob")
    assert (faculty["name"], faculty["code"]) == ("School of Business", "SOB")
    assert client.get(f"/api/faculties/{faculty['id']}").json() == faculty


def test_update_changes_only_what_is_sent(client, faculty):
    response = client.patch(f"/api/faculties/{faculty['id']}", json={"code": "ENG"})
    assert response.status_code == 200
    assert response.json() == {**faculty, "code": "ENG"}


@pytest.mark.parametrize(
    "data",
    [
        {"name": "   ", "code": "X"},
        {"name": "Law", "code": "has space"},
        {"name": "Law"},
        {"name": "Law", "code": "LAW", "typo": 1},
    ],
)
def test_invalid_input_is_rejected(client, data):
    assert client.post("/api/faculties", json=data).status_code == 422


def test_null_cannot_blank_out_a_field(client, faculty):
    response = client.patch(f"/api/faculties/{faculty['id']}", json={"name": None})
    assert response.status_code == 422


def test_duplicate_code_is_refused_whatever_its_case(client, faculty):
    response = client.post("/api/faculties", json={"name": "Other", "code": "soe"})
    assert response.status_code == 409
    assert response.json()["detail"] == "A faculty with this code already exists."


def test_update_to_a_duplicate_is_refused(client, faculty):
    other = create(client, "faculties", name="Other", code="OTH")
    response = client.patch(f"/api/faculties/{other['id']}", json={"code": "SOE"})
    assert response.status_code == 409


def test_two_faculties_can_use_the_same_department_name(client, department):
    other = create(client, "faculties", name="Other", code="OTH")
    create(client, "departments", faculty_id=other["id"], name="Computing", code="COM")

    response = client.post(
        "/api/departments",
        json={"faculty_id": other["id"], "name": "Computing", "code": "NEW"},
    )
    assert response.status_code == 409


def test_a_course_can_have_one_batch_per_year(client, course, batch):
    response = client.post(
        "/api/batches", json={"course_id": course["id"], "intake_year": 2023}
    )
    assert response.status_code == 409


def test_list_returns_only_children_of_the_given_parent(client, department):
    other = create(client, "faculties", name="Other", code="OTH")
    create(client, "departments", faculty_id=other["id"], name="Law", code="LAW")

    response = client.get(
        "/api/departments", params={"faculty_id": department["faculty_id"]}
    )
    assert response.json() == [department]


@pytest.mark.parametrize(
    ("path", "data"),
    [
        ("departments", {"faculty_id": 999999, "name": "X", "code": "X"}),
        ("courses", {"department_id": 999999, "name": "X", "code": "X"}),
        ("batches", {"course_id": 999999, "intake_year": 2023}),
        ("sections", {"batch_id": 999999, "name": "B"}),
    ],
)
def test_parent_must_exist(client, path, data):
    assert client.post(f"/api/{path}", json=data).status_code == 404


@pytest.mark.parametrize(
    "path", ["faculties", "departments", "courses", "batches", "sections"]
)
def test_missing_row_gives_404(client, path):
    url = f"/api/{path}/999999"
    assert client.get(url).status_code == 404
    assert client.patch(url, json={}).status_code == 404
    assert client.delete(url).status_code == 404


def test_parents_with_children_cannot_be_deleted(client, faculty, department, course, batch):
    for path, row in [
        ("faculties", faculty),
        ("departments", department),
        ("courses", course),
    ]:
        response = client.delete(f"/api/{path}/{row['id']}")
        assert response.status_code == 409
        assert "still has" in response.json()["detail"]
        assert client.get(f"/api/{path}/{row['id']}").status_code == 200


def test_everything_can_be_deleted_from_the_bottom_up(
    client, faculty, department, course, batch
):
    for path, row in [
        ("batches", batch),
        ("courses", course),
        ("departments", department),
        ("faculties", faculty),
    ]:
        assert client.delete(f"/api/{path}/{row['id']}").status_code == 204
    assert sections_of(client, batch) == []


def test_new_batch_gets_section_a(client, batch):
    assert [s["name"] for s in sections_of(client, batch)] == ["A"]


def test_batch_keeps_at_least_one_section(client, batch):
    section_a = sections_of(client, batch)[0]
    section_b = create(client, "sections", batch_id=batch["id"], name="b")
    assert section_b["name"] == "B"

    assert client.delete(f"/api/sections/{section_a['id']}").status_code == 204
    assert client.delete(f"/api/sections/{section_b['id']}").status_code == 409
    assert sections_of(client, batch) == [section_b]
