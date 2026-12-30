"""Moving students, seating late ones, and publishing."""

import pytest
from test_exam_rooms import add_benches, board_exam, choose
from test_exams import new_day, new_exam, new_paper, post
from test_permissions import a, admin_a, b  # noqa: F401  (fixtures)
from test_plans import day, make, read, read_room, seats, url  # noqa: F401
from test_students import add  # noqa: F401  (fixture)

# The plan of the "day" fixture, in rows 1, 3 and 4 (the bench in row 2 is broken):
#   R1 -  R4
#   R2 -  R5
#   R3 -  R6


def student_id(client, roll_number):
    found = client.get("/api/students", params={"search": roll_number}).json()
    return found["items"][0]["id"]


def move(client, day, roll_number, room_id, row, seat, status=200, version=None):  # noqa: F811
    response = client.put(
        f"{url(day)}/students/{student_id(client, roll_number)}",
        json={
            "version": version or read(client, day)["version"],
            "room_id": room_id,
            "row_number": row,
            "column_number": 1,
            "seat_number": seat,
        },
    )
    assert response.status_code == status, response.text
    return response.json()


def change(client, day, action, status=204, version=None):  # noqa: F811
    version = version or read(client, day)["version"]
    response = client.post(f"{url(day)}/{action}", json={"version": version})
    assert response.status_code == status, response.text
    return response.json()["detail"] if status != 204 else None


def unpublish(client, day):  # noqa: F811
    return client.post(f"{url(day)}/unpublish").status_code


@pytest.fixture
def plan(client, day):  # noqa: F811
    return make(client, day)


def test_move_to_an_empty_seat(client, a, day, plan):  # noqa: F811
    assert plan["moved_count"] == 0
    result = move(client, day, "R1", a["rooms"], 1, 2)
    assert result == {"same_paper": ["R1"]}  # now beside R4
    assert seats(client, day, a["rooms"])["R1"] == (1, 2)
    after = read(client, day)
    assert (after["moved_count"], after["problems"]["never"]) == (1, 1)
    assert after["is_outdated"] is False
    assert move(client, day, "R1", a["rooms"], 1, 1) == {"same_paper": []}


def test_swap_two_students(client, a, day, plan):  # noqa: F811
    before = seats(client, day, a["rooms"])
    move(client, day, "R1", a["rooms"], *before["R6"])
    after = seats(client, day, a["rooms"])
    assert after == before | {"R1": before["R6"], "R6": before["R1"]}
    assert read(client, day)["moved_count"] == 2


def test_move_and_swap_between_rooms(client, a, day):  # noqa: F811
    other = post(client, "rooms", building_id=a["buildings"], name="102", floor=1)["id"]
    add_benches(client, other, (2, False))
    choose(client, day, a["rooms"], other)
    make(client, day)
    move(client, day, "R1", other, 1, 1)
    assert seats(client, day, other) == {"R1": (1, 1)}
    move(client, day, "R1", a["rooms"], 3, 1)
    assert seats(client, day, other) == {"R2": (1, 1)}
    names = [room["name"] for room in read_room(client, day, other)["rooms"]]
    assert names == ["101", "102"]


def test_seats_that_do_not_exist(client, a, b, day, plan):  # noqa: F811
    move(client, day, "R1", a["rooms"], 1, 4, 400)
    move(client, day, "R1", a["rooms"], 2, 1, 400)  # broken
    move(client, day, "R1", a["rooms"], 9, 1, 400)
    move(client, day, "R1", b["rooms"], 1, 1, 400)
    move(client, day, "R1", a["rooms"], 0, 1, 422)
    response = client.put(
        f"{url(day)}/students/999999",
        json={
            "version": plan["version"],
            "room_id": a["rooms"],
            "row_number": 1,
            "column_number": 1,
            "seat_number": 1,
        },
    )
    assert response.status_code == 404


def test_refused_if_the_plan_changed_meanwhile(client, a, day, plan):  # noqa: F811
    old = plan["version"]
    move(client, day, "R1", a["rooms"], 1, 2)
    refused = move(client, day, "R2", a["rooms"], 3, 2, 409, version=old)
    assert "changed since" in refused["detail"]
    change(client, day, "publish", 409, version=old)
    change(client, day, "update", 409, version=old)


def test_late_students_get_a_seat_and_nobody_else_moves(client, add, a, day, plan):  # noqa: F811
    before = seats(client, day, a["rooms"])
    change(client, day, "update", 409)  # nothing to do
    add(a["sections"], "R0")
    left = student_id(client, "R5")
    client.patch(f"/api/students/{left}", json={"is_active": False})
    outdated = read(client, day)
    assert (outdated["to_seat"], outdated["to_remove"]) == (1, 1)

    change(client, day, "update")
    after = seats(client, day, a["rooms"])
    assert after.pop("R0") == before.pop("R5")  # the only seat without a problem
    assert after == before
    current = read(client, day)
    assert current["is_outdated"] is False
    assert (current["to_seat"], current["to_remove"]) == (0, 0)


def test_late_students_can_need_another_room(client, add, a, day, plan):  # noqa: F811
    for number in range(4):
        add(a["sections"], f"S{number}")
    assert "1 more seat is needed" in change(client, day, "update", 400)
    other = post(client, "rooms", building_id=a["buildings"], name="102", floor=1)["id"]
    add_benches(client, other, (1, False))
    choose(client, day, a["rooms"], other)
    change(client, day, "update")
    assert len(seats(client, day, other)) == 1
    # A room that is still empty can be removed, but one with students can't.
    choose(client, day, other)
    assert "Room 101 has students" in change(client, day, "update", 409)


def test_changed_benches_need_a_new_plan(client, a, day, plan):  # noqa: F811
    add_benches(client, a["rooms"], *[(3, False)] * 5)
    assert "Make a new plan" in change(client, day, "update", 409)


def test_student_with_another_paper_gets_a_new_seat(client, add, a, day, plan):  # noqa: F811
    batch = post(client, "batches", course_id=a["courses"], intake_year=2020)
    section = post(client, "sections", batch_id=batch["id"], name="B")
    physics = new_paper(client, day, batch["id"], subject="Physics")
    path = f"/api/students/{student_id(client, 'R5')}"
    assert client.patch(path, json={"section_id": section["id"]}).status_code == 200
    change(client, day, "update")
    papers = {
        s["roll_number"]: s["paper_id"]
        for s in read_room(client, day, a["rooms"])["seats"]
    }
    assert len(papers) == 6 and papers["R5"] == physics["id"]


def test_published_plans_are_locked(client, a, day, plan):  # noqa: F811
    change(client, day, "publish")
    published = read(client, day)
    assert published["published_at"] and read_room(client, day, a["rooms"])["is_published"]
    change(client, day, "publish", 409)
    change(client, day, "update", 409)
    move(client, day, "R1", a["rooms"], 1, 2, 409)
    assert "Unpublish it first" in make(client, day, 409)

    paper = f"/api/papers/{day['paper']['id']}"
    another = {"exam_day_id": day["id"], "subject": "Physics", "batch_ids": [a["batches"]]}
    date = f"/api/exam-days/{day['id']}"
    for response in (
        client.delete(url(day)),
        client.delete(date),
        client.patch(date, json={"held_on": "2027-03-01"}),
        client.delete(paper),
        client.patch(paper, json={"batch_ids": [a["batches"]]}),
        client.post("/api/papers", json=another),
        choose(client, day),
    ):
        assert response.status_code == 409 and "published" in response.json()["detail"]
    assert client.patch(paper, json={"subject": "Mathematics"}).status_code == 200
    # Only the new name is different. Nobody has moved.
    [paper_now] = read(client, day)["papers"]
    assert paper_now["subject"] == "Mathematics"
    published["papers"] = [paper_now]
    assert read(client, day) == published

    assert unpublish(client, day) == 204
    assert unpublish(client, day) == 409
    move(client, day, "R1", a["rooms"], 1, 2)


def test_publishing_after_a_late_student(client, add, a, day, plan):  # noqa: F811
    change(client, day, "publish")
    add(a["sections"], "R0")
    assert read(client, day)["is_outdated"] is True
    unpublish(client, day)
    assert "out of date" in change(client, day, "publish", 409)
    change(client, day, "update")
    change(client, day, "publish")


def test_no_publishing_with_a_clash(client, a, day, plan):  # noqa: F811
    # Moving the date brings R3 to a day where they already resit another exam.
    batch = post(client, "batches", course_id=a["courses"], intake_year=2020)
    other = new_day(client, new_exam(client, a, name="Second"), "2027-01-09")
    paper = new_paper(client, other, batch["id"], subject="Physics")
    path = f"/api/papers/{paper['id']}/resits"
    client.post(path, json={"student_id": student_id(client, "R3")})
    moved = client.patch(f"/api/exam-days/{day['id']}", json={"held_on": "2027-01-09"})
    assert moved.status_code == 200
    assert read(client, day)["is_outdated"] is False
    assert "R3 has more than one paper" in change(client, day, "publish", 409)


def test_find_a_student(client, a, day, plan):  # noqa: F811
    path = f"{url(day)}/students"
    [found] = client.get(path, params={"search": "r3"}).json()["items"]
    # Row 4 is the fourth row with benches, even if one of them is broken.
    assert (found["room_name"], found["bench"], found["seat_number"]) == ("101", "D1", 1)
    assert found["subject"] == "Maths"
    assert client.get(path, params={"search": "ram"}).json()["total"] == 6
    assert client.get(path, params={"search": "%"}).json()["total"] == 0
    assert client.get(path).status_code == 422


def test_without_a_plan(client, day):  # noqa: F811
    version = "00000000-0000-0000-0000-000000000000"
    change(client, day, "publish", 404, version=version)
    assert unpublish(client, day) == 404
    found = client.get(f"{url(day)}/students", params={"search": "R1"}).json()
    assert found == {"total": 0, "items": []}


def test_faculty_admin_publishes_only_their_own(client, admin_a, a, b, day, plan):  # noqa: F811
    change(admin_a, day, "publish")
    assert unpublish(admin_a, day) == 204
    for hidden in (new_exam(client, b), board_exam(client)):
        other = new_day(client, hidden, "2027-02-01")
        for action in ("publish", "update"):
            change(admin_a, other, action, 404, version=plan["version"])
        assert unpublish(admin_a, other) == 404
        path = f"{url(other)}/students"
        assert admin_a.get(path, params={"search": "R"}).status_code == 404


def test_the_routine_shows_how_far_a_plan_is(client, day):  # noqa: F811
    def plan_status():
        [entry] = client.get(f"/api/exams/{day['exam_id']}/routine").json()
        return entry["plan_status"]

    assert plan_status() is None
    make(client, day)
    assert plan_status() == "draft"
    change(client, day, "publish")
    assert plan_status() == "published"
