"""Saving and reading seat plans. The engine itself is tested in test_seating.py."""

import pytest
from test_exam_rooms import add_benches, board_exam, choose
from test_exams import new_day, new_exam, new_paper, post
from test_permissions import a, admin_a, b  # noqa: F401  (fixtures)
from test_students import add  # noqa: F401  (fixture)


@pytest.fixture
def day(client, add, a):  # noqa: F811
    """Six students of one paper, and a room with three benches of three."""
    for number in range(1, 7):
        assert add(a["sections"], f"R{number}").status_code == 201
    day = new_day(client, new_exam(client, a))
    day["paper"] = new_paper(client, day, a["batches"])
    add_benches(client, a["rooms"], (3, False), (3, True), (3, False), (3, False))
    choose(client, day, a["rooms"])
    return day


def url(day):
    return f"/api/exam-days/{day['id']}/plan"


def make(client, day, status=204, **settings):
    response = client.put(url(day), json=settings)
    assert response.status_code == status, response.text
    return response.json()["detail"] if status != 204 else read(client, day)


def read(client, day):
    return client.get(url(day)).json()


def read_room(client, day, room_id):
    return client.get(f"{url(day)}/rooms/{room_id}").json()


def seats(client, day, room_id):
    return {
        s["roll_number"]: (s["row_number"], s["seat_number"])
        for s in read_room(client, day, room_id)["seats"]
    }


def test_make_and_read_a_plan(client, a, day):  # noqa: F811
    assert read(client, day) is None
    plan = make(client, day)
    assert plan["is_outdated"] is False
    assert plan["settings"]["side_rule"] == "never"
    assert plan["problems"] == {"never": 0, "avoid": 2}
    [room] = plan["rooms"]
    assert (room["name"], room["student_count"]) == ("101", 6)

    # Column by column. Row 2 is the broken bench, and nobody sits side by side.
    assert seats(client, day, a["rooms"]) == {
        "R1": (1, 1), "R2": (3, 1), "R3": (4, 1),
        "R4": (1, 3), "R5": (3, 3), "R6": (4, 3),
    }  # fmt: skip
    details = read_room(client, day, a["rooms"])
    assert len(details["benches"]) == 4
    assert details["papers"][0]["student_count"] == 6
    broken = {s["roll_number"]: s["broken_rule"] for s in details["seats"]}
    assert broken["R1"] is None and broken["R2"] == "avoid"


def test_the_plan_has_a_map_of_each_room(client, a, day):  # noqa: F811
    plan = make(client, day)
    [room] = plan["rooms"]
    details = read_room(client, day, a["rooms"])
    assert room["benches"] == details["benches"]
    assert plan["papers"] == details["papers"]

    def places(seats):
        keys = ("row_number", "column_number", "seat_number", "paper_id")
        return sorted(tuple(seat[key] for key in keys) for seat in seats)

    assert places(room["seats"]) == places(details["seats"])
    # The maps need no names, so they don't send any.
    assert "full_name" not in room["seats"][0]


def test_settings_are_used_and_kept(client, a, day):  # noqa: F811
    plan = make(client, day, fill_order="row", front_rule="allow", leave_gap=True)
    assert plan["settings"]["fill_order"] == "row"
    assert plan["problems"] == {"never": 0, "avoid": 0}
    assert seats(client, day, a["rooms"])["R2"] == (1, 3)
    assert client.put(url(day), json={"fill_order": "random"}).status_code == 422


def test_resitting_students_come_first(client, add, a, day):  # noqa: F811
    batch = post(client, "batches", course_id=a["courses"], intake_year=2020)
    section = post(client, "sections", batch_id=batch["id"], name="B")
    senior = add(section["id"], "Z9").json()
    path = f"papers/{day['paper']['id']}/resits"
    client.post(f"/api/{path}", json={"student_id": senior["id"]})
    make(client, day)
    assert seats(client, day, a["rooms"])["Z9"] == (1, 1)


def test_refused_without_students_rooms_or_seats(client, add, a, day):  # noqa: F811
    for number in range(7, 11):
        add(a["sections"], f"R{number}")
    assert "10 students, but only 9 seats" in make(client, day, 400)
    choose(client, day)
    assert "only 0 seats" in make(client, day, 400)
    client.delete(f"/api/papers/{day['paper']['id']}")
    assert "Nobody" in make(client, day, 400)
    assert read(client, day) is None


def test_gap_message_suggests_using_every_seat(client, add, a, day):  # noqa: F811
    add(a["sections"], "R7")
    assert "or use every seat" in make(client, day, 400, leave_gap=True)


def test_refused_while_students_have_a_clash(client, add, a, day):  # noqa: F811
    batch = post(client, "batches", course_id=a["courses"], intake_year=2020)
    other = new_paper(client, day, batch["id"], subject="Physics")
    student = client.get("/api/students", params={"search": "R3"}).json()["items"][0]
    path = f"/api/papers/{other['id']}/resits"
    client.post(path, json={"student_id": student["id"]})
    assert "R3 has more than one paper" in make(client, day, 409)


def test_changes_make_a_plan_outdated(client, add, a, day):  # noqa: F811
    room_id = a["rooms"]

    def check(change):
        assert make(client, day)["is_outdated"] is False
        change()
        assert read(client, day)["is_outdated"] is True
        assert read_room(client, day, room_id)["is_outdated"] is True

    check(lambda: add(a["sections"], "R0"))
    student = client.get("/api/students", params={"search": "R0"}).json()["items"][0]
    path = f"/api/students/{student['id']}"
    check(lambda: client.patch(path, json={"is_active": False}))
    check(lambda: add_benches(client, room_id, (3, False), (3, False), (6, False)))
    check(lambda: choose(client, day))
    choose(client, day, room_id)

    # A new name changes nothing about the seats.
    make(client, day)
    client.patch(path, json={"full_name": "Someone Else"})
    client.patch(f"/api/rooms/{room_id}", json={"name": "102"})
    assert read(client, day)["is_outdated"] is False


def test_a_plan_keeps_the_room_as_it_was(client, a, day):  # noqa: F811
    make(client, day)
    before = read_room(client, day, a["rooms"])
    add_benches(client, a["rooms"], (1, False))
    after = read_room(client, day, a["rooms"])
    assert (after["benches"], after["seats"]) == (before["benches"], before["seats"])


def test_deleting(client, a, day):  # noqa: F811
    make(client, day)
    student = client.get("/api/students", params={"search": "R1"}).json()["items"][0]
    path = f"/api/students/{student['id']}"
    assert "Mark them as left" in client.delete(path).json()["detail"]
    choose(client, day)  # the plan still uses the room
    room = f"/api/rooms/{a['rooms']}"
    assert client.delete(room).status_code == 409

    assert client.delete(url(day)).status_code == 204
    assert client.delete(url(day)).status_code == 404
    assert client.delete(path).status_code == 204
    assert client.delete(room).status_code == 204


def test_deleting_a_date_or_paper_with_a_plan(client, a, day):  # noqa: F811
    make(client, day)
    assert client.delete(f"/api/papers/{day['paper']['id']}").status_code == 204
    plan = read(client, day)
    assert plan["is_outdated"] and plan["rooms"][0]["student_count"] == 0
    assert client.delete(f"/api/exam-days/{day['id']}").status_code == 204


def test_rooms_are_in_natural_order(client, a, day):  # noqa: F811
    ids = [a["rooms"]]
    for name in ("10", "9", "Hall"):
        room = post(client, "rooms", building_id=a["buildings"], name=name, floor=0)
        add_benches(client, room["id"], (2, False))
        ids.append(room["id"])
    choose(client, day, *ids)
    rooms = make(client, day, use_all_rooms=True)["rooms"]
    assert [room["name"] for room in rooms] == ["9", "10", "101", "Hall"]


def test_a_room_knows_which_rooms_are_empty(client, a, day):  # noqa: F811
    hall = post(client, "rooms", building_id=a["buildings"], name="Hall", floor=0)
    add_benches(client, hall["id"], (2, False))
    choose(client, day, a["rooms"], hall["id"])
    make(client, day)
    rooms = read_room(client, day, a["rooms"])["rooms"]
    assert {room["name"]: room["is_empty"] for room in rooms} == {"101": False, "Hall": True}


def test_faculty_admin_stays_in_own_faculty(client, admin_a, a, b, day):  # noqa: F811
    make(admin_a, day)
    for hidden in (new_exam(client, b), board_exam(client)):
        other = new_day(client, hidden, "2027-02-01")
        assert admin_a.get(url(other)).status_code == 404
        assert admin_a.put(url(other), json={}).status_code == 404
        assert admin_a.delete(url(other)).status_code == 404
        assert admin_a.get(f"{url(other)}/rooms/{a['rooms']}").status_code == 404
    assert client.get(f"{url(day)}/rooms/{b['rooms']}").status_code == 404
