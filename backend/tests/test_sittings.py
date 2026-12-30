"""Resitting students, the student list of a paper, and clashes.

"Junior" is batch CA 2024, and "senior" is batch CA 2023 with section a.
"""

import pytest
from test_exams import new_day, new_exam, new_paper, post, routine
from test_permissions import a, admin_a, b  # noqa: F401  (fixtures)
from test_students import add  # noqa: F401  (fixture)


@pytest.fixture
def junior(client, a):  # noqa: F811
    batch = post(client, "batches", course_id=a["courses"], intake_year=2024)
    [section] = client.get("/api/sections", params={"batch_id": batch["id"]}).json()
    return {"batch": batch["id"], "section": section["id"]}


@pytest.fixture
def exam(client, a):  # noqa: F811
    return new_exam(client, a)


@pytest.fixture
def day(client, exam):
    return new_day(client, exam)


@pytest.fixture
def paper(client, day, junior):
    return new_paper(client, day, junior["batch"])


@pytest.fixture
def senior(add, a):  # noqa: F811
    return add(a["sections"], "S1", "Senior One").json()


def resit(client, paper, student):
    return client.post(
        f"/api/papers/{paper['id']}/resits", json={"student_id": student["id"]}
    )


def read(client, paper):
    return client.get(f"/api/papers/{paper['id']}/students").json()


def rolls(students):
    return [student["roll_number"] for student in students]


def test_resits_come_first(client, add, a, exam, junior, paper, senior):  # noqa: F811
    add(junior["section"], "J2")
    add(junior["section"], "J1")
    left = add(junior["section"], "J3").json()
    client.patch(f"/api/students/{left['id']}", json={"is_active": False})
    another = add(a["sections"], "S0").json()
    for student in (senior, another):
        assert resit(client, paper, student).status_code == 204

    result = read(client, paper)
    assert rolls(result["resits"]) == ["S0", "S1"]
    assert rolls(result["students"]) == ["J1", "J2"]
    assert result["resits"][0]["intake_year"] == 2023
    assert (result["exam_name"], result["held_on"]) == ("First Term", "2027-01-05")
    [found] = routine(client, exam)[0]["papers"]
    assert (found["resit_count"], found["batches"][0]["student_count"]) == (2, 2)

    url = f"/api/papers/{paper['id']}/resits/{another['id']}"
    assert client.delete(url).status_code == 204
    assert client.delete(url).status_code == 404
    assert rolls(read(client, paper)["resits"]) == ["S1"]


def test_who_can_resit(client, add, b, junior, paper, senior):  # noqa: F811
    own = add(junior["section"], "J1").json()
    assert "their batch" in resit(client, paper, own).json()["detail"]
    other_faculty = add(b["sections"], "B1").json()
    assert resit(client, paper, other_faculty).status_code == 400
    assert resit(client, paper, {"id": 999999}).status_code == 404

    assert resit(client, paper, senior).status_code == 204
    again = resit(client, paper, senior)
    assert again.status_code == 409 and "already resitting" in again.json()["detail"]

    left = add(b["sections"], "B2").json()
    client.patch(f"/api/students/{left['id']}", json={"is_active": False})
    board = post(client, "exams", name="Final", kind="board", start_time="10:00")
    board_paper = new_paper(client, new_day(client, board), junior["batch"], status=409)
    assert "already has a paper" in board_paper["detail"]
    board_paper = new_paper(
        client, new_day(client, board, "2027-02-01"), junior["batch"]
    )
    assert resit(client, board_paper, other_faculty).status_code == 204
    assert "has left" in resit(client, board_paper, left).json()["detail"]


def test_a_student_is_never_counted_twice(
    client, exam, junior, paper, senior, a  # noqa: F811
):
    resit(client, paper, senior)
    both = {"batch_ids": [junior["batch"], a["batches"]]}
    client.patch(f"/api/papers/{paper['id']}", json=both)
    result = read(client, paper)
    assert (rolls(result["resits"]), result["students"]) == (["S1"], [])
    [found] = routine(client, exam)[0]["papers"]
    counts = [batch["student_count"] for batch in found["batches"]]
    assert found["resit_count"] + sum(counts) == 1
    assert result["clashes"] == []


def test_one_who_left_is_listed_but_not_counted(client, exam, paper, senior):
    resit(client, paper, senior)
    client.patch(f"/api/students/{senior['id']}", json={"is_active": False})
    assert read(client, paper)["resits"][0]["is_active"] is False
    assert routine(client, exam)[0]["papers"][0]["resit_count"] == 0


def test_clash_with_own_batch(
    client, add, a, exam, day, paper, senior, junior  # noqa: F811
):
    add(a["sections"], "S2")  # sits only the batch's paper, so has no clash
    resit(client, paper, senior)
    assert routine(client, exam)[0]["clashes"] == []

    physics = new_paper(client, day, a["batches"], subject="Physics")
    expected = {
        "student_id": senior["id"],
        "roll_number": "S1",
        "full_name": "Senior One",
        "subjects": ["Maths", "Physics"],
    }
    assert routine(client, exam)[0]["clashes"] == [expected]
    for one in (paper, physics):
        assert read(client, one)["clashes"] == [expected]

    client.patch(f"/api/students/{senior['id']}", json={"is_active": False})
    assert routine(client, exam)[0]["clashes"] == []


def test_clash_between_exams_and_after_moving_a_date(
    client, exam, day, paper, junior, senior, a  # noqa: F811
):
    board = post(client, "exams", name="Final", kind="board", start_time="10:00")
    board_day = new_day(client, board, "2027-01-06")
    new_paper(client, board_day, a["batches"], subject="History")
    resit(client, paper, senior)
    assert routine(client, exam)[0]["clashes"] == []

    url = f"/api/exam-days/{board_day['id']}"
    assert client.patch(url, json={"held_on": "2027-01-05"}).status_code == 200
    for one in (exam, board):
        [clash] = routine(client, one)[0]["clashes"]
        assert clash["subjects"] == ["History", "Maths"]


def test_two_resits_on_one_date_clash(client, exam, day, paper, senior, a):  # noqa: F811
    third = post(client, "batches", course_id=a["courses"], intake_year=2025)
    other = new_paper(client, day, third["id"], subject="Physics")
    resit(client, paper, senior)
    resit(client, other, senior)
    assert len(routine(client, exam)[0]["clashes"]) == 1


def test_deleting(client, paper, senior):
    resit(client, paper, senior)
    url = f"/api/students/{senior['id']}"
    assert "resitting" in client.delete(url).json()["detail"]
    assert client.delete(f"/api/papers/{paper['id']}").status_code == 204
    assert client.delete(url).status_code == 204


def test_faculty_admin_stays_in_own_faculty(
    client, admin_a, add, b, paper, senior  # noqa: F811
):
    foreign = add(b["sections"], "B1").json()
    day_b = new_day(client, new_exam(client, b))
    paper_b = new_paper(client, day_b, b["batches"])
    assert resit(admin_a, paper, senior).status_code == 204
    assert resit(admin_a, paper, foreign).status_code == 404
    assert resit(admin_a, paper_b, senior).status_code == 404
    url = f"/api/papers/{paper_b['id']}"
    assert admin_a.get(f"{url}/students").status_code == 404
    assert admin_a.delete(f"{url}/resits/{foreign['id']}").status_code == 404
    assert admin_a.get(f"/api/papers/{paper['id']}/students").status_code == 200
