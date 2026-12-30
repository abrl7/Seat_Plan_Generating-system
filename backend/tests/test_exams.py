"""Exams and their routine. Faculties A and B come from test_permissions."""

import pytest
from test_permissions import a, admin_a, b  # noqa: F401  (fixtures)
from test_students import add  # noqa: F401  (fixture)


def post(client, path, status=201, **data):
    response = client.post(f"/api/{path}", json=data)
    assert response.status_code == status, response.text
    return response.json()


def new_exam(client, faculty, name="First Term", **data):
    return post(
        client,
        "exams",
        name=name,
        start_time="10:00",
        faculty_id=faculty["faculties"],
        **data,
    )


def new_day(client, exam, held_on="2027-01-05", **options):
    return post(client, "exam-days", exam_id=exam["id"], held_on=held_on, **options)


def new_paper(client, day, *batch_ids, subject="Maths", **options):
    return post(
        client,
        "papers",
        exam_day_id=day["id"],
        subject=subject,
        batch_ids=list(batch_ids),
        **options,
    )


def routine(client, exam):
    return client.get(f"/api/exams/{exam['id']}/routine").json()


@pytest.fixture
def exam(client, a):  # noqa: F811
    return new_exam(client, a)


@pytest.fixture
def day(client, exam):
    return new_day(client, exam)


@pytest.fixture
def second_batch(client, a):  # noqa: F811
    return post(client, "batches", course_id=a["courses"], intake_year=2024)["id"]


def test_kind_must_match_faculty(client, a):  # noqa: F811
    base = {"name": "X", "start_time": "10:00"}
    faculty_id = a["faculties"]
    post(client, "exams", 400, **base)
    post(client, "exams", 400, **base, kind="board", faculty_id=faculty_id)
    post(client, "exams", 404, **base, faculty_id=999999)
    post(client, "exams", 422, **base, kind="other")
    assert post(client, "exams", **base, kind="board")["faculty_id"] is None


def test_exam_names_are_unique_per_faculty(client, a, b, exam):  # noqa: F811
    new_exam(client, b)
    post(
        client, "exams", 409, name="First Term", start_time="10:00",
        faculty_id=a["faculties"],
    )  # fmt: skip
    board = {"name": "Final", "start_time": "10:00", "kind": "board"}
    post(client, "exams", **board)
    post(client, "exams", 409, **board)


def test_update_exam(client, exam):
    url = f"/api/exams/{exam['id']}"
    changed = client.patch(url, json={"start_time": "13:30"}).json()
    assert changed == {**exam, "start_time": "13:30:00"}
    for change in ({"kind": "board"}, {"faculty_id": 1}, {"name": None}):
        assert client.patch(url, json=change).status_code == 422


def test_routine_is_in_order_and_counts_students(
    client, add, a, exam, second_batch  # noqa: F811
):
    add(a["sections"], "1")
    left = add(a["sections"], "2").json()
    client.patch(f"/api/students/{left['id']}", json={"is_active": False})

    later, sooner = (new_day(client, exam, f"2027-01-{n}") for n in ("09", "05"))
    new_paper(client, sooner, second_batch, subject="Physics", code="phy-1")
    new_paper(client, sooner, a["batches"], subject="Maths", code="")
    result = routine(client, exam)

    assert [entry["id"] for entry in result] == [sooner["id"], later["id"]]
    maths, physics = result[0]["papers"]
    assert (maths["code"], physics["code"]) == (None, "PHY-1")
    assert maths["batches"] == [
        {
            "id": a["batches"],
            "course_code": "CA",
            "intake_year": 2023,
            "student_count": 1,  # not the one who left
        }
    ]
    # A student added later is included without changing the paper.
    add(a["sections"], "3")
    count = routine(client, exam)[0]["papers"][0]["batches"][0]["student_count"]
    assert count == 2


def test_batches_can_share_a_paper(client, a, exam, day, second_batch):  # noqa: F811
    paper = new_paper(client, day, a["batches"], second_batch, second_batch)
    url = f"/api/papers/{paper['id']}"

    def batch_ids():
        [found] = routine(client, exam)[0]["papers"]
        return {batch["id"] for batch in found["batches"]}

    assert batch_ids() == {a["batches"], second_batch}
    assert client.patch(url, json={"subject": "Maths II"}).status_code == 200
    assert batch_ids() == {a["batches"], second_batch}
    assert client.patch(url, json={"batch_ids": [second_batch]}).status_code == 200
    assert batch_ids() == {second_batch}
    for empty in ([], None):
        assert client.patch(url, json={"batch_ids": empty}).status_code == 422


def test_one_paper_per_batch_per_date(client, a, exam, day, second_batch):  # noqa: F811
    new_paper(client, day, a["batches"])
    error = new_paper(client, day, a["batches"], subject="Physics", status=409)
    assert "CA 2023 intake" in error["detail"] and "Maths" in error["detail"]

    # Not in another exam on the same date either.
    board = post(client, "exams", name="Final", kind="board", start_time="10:00")
    new_paper(client, new_day(client, board), a["batches"], status=409)

    # Not by editing a paper, and not by moving a date.
    other = new_paper(client, day, second_batch, subject="Physics")
    both = {"batch_ids": [a["batches"], second_batch]}
    assert client.patch(f"/api/papers/{other['id']}", json=both).status_code == 409
    board_day = new_day(client, board, "2027-01-06")
    new_paper(client, board_day, a["batches"])
    move = {"held_on": "2027-01-05"}
    url = f"/api/exam-days/{board_day['id']}"
    assert client.patch(url, json=move).status_code == 409
    assert routine(client, board)[1]["held_on"] == "2027-01-06"
    assert client.patch(url, json={"held_on": "2027-01-07"}).status_code == 200
    # Saving a date without changing it is fine.
    assert client.patch(url, json={"held_on": "2027-01-07"}).status_code == 200


def test_internal_exam_only_takes_its_own_batches(client, a, b, exam, day):  # noqa: F811
    listed = client.get(f"/api/exams/{exam['id']}/batches").json()
    assert [batch["id"] for batch in listed] == [a["batches"]]
    new_paper(client, day, a["batches"], b["batches"], status=400)
    new_paper(client, day, 999999, status=400)

    board = post(client, "exams", name="Final", kind="board", start_time="10:00")
    listed = client.get(f"/api/exams/{board['id']}/batches").json()
    assert {batch["id"] for batch in listed} == {a["batches"], b["batches"]}
    new_paper(client, new_day(client, board), a["batches"], b["batches"])


def test_duplicates_and_bad_dates(client, a, exam, day, second_batch):  # noqa: F811
    new_day(client, exam, status=409)
    for held_on in ("0206-01-05", "2027-02-30", ""):
        new_day(client, exam, held_on, status=422)
    new_paper(client, day, a["batches"])
    new_paper(client, day, second_batch, status=409)


def test_deleting(client, a, exam, day):  # noqa: F811
    new_paper(client, day, a["batches"])
    batch_url, exam_url = f"/api/batches/{a['batches']}", f"/api/exams/{exam['id']}"
    faculty_url = f"/api/faculties/{a['faculties']}"
    assert "papers" in client.delete(batch_url).json()["detail"]
    assert client.delete(exam_url).status_code == 409
    # A date takes its papers with it.
    assert client.delete(f"/api/exam-days/{day['id']}").status_code == 204
    assert client.delete(batch_url).status_code == 204
    assert client.delete(faculty_url).status_code == 409
    assert client.delete(exam_url).status_code == 204


def test_faculty_admin_stays_in_own_faculty(client, admin_a, a, b):  # noqa: F811
    own = new_exam(admin_a, a)
    paper = new_paper(admin_a, new_day(admin_a, own), a["batches"])
    assert client.get(f"/api/exams/{own['id']}/routine").json()[0]["papers"]
    times = {"name": "X", "start_time": "10:00"}
    post(admin_a, "exams", 403, **times, kind="board")
    post(admin_a, "exams", 404, **times, faculty_id=b["faculties"])

    board = post(client, "exams", name="Final", kind="board", start_time="10:00")
    for hidden, batch in ((new_exam(client, b), b), (board, a)):
        day = new_day(client, hidden, "2027-02-01")
        other = new_paper(client, day, batch["batches"])
        new_day(admin_a, hidden, "2027-03-01", status=404)
        new_paper(admin_a, day, a["batches"], subject="Y", status=404)
        for path in ("", "/routine", "/batches"):
            url = f"/api/exams/{hidden['id']}{path}"
            assert admin_a.get(url).status_code == 404
        for url, change in (
            (f"/api/exams/{hidden['id']}", {"name": "HACKED"}),
            (f"/api/exam-days/{day['id']}", {"held_on": "2027-04-01"}),
            (f"/api/papers/{other['id']}", {"subject": "HACKED"}),
        ):
            assert admin_a.patch(url, json=change).status_code == 404
            assert admin_a.delete(url).status_code == 404

    assert [row["id"] for row in admin_a.get("/api/exams").json()] == [own["id"]]
    assert admin_a.delete(f"/api/papers/{paper['id']}").status_code == 204
