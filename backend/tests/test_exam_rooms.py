"""Rooms for an exam date. Faculties A and B come from test_permissions."""

import pytest
from test_exams import new_day, new_exam, new_paper, post, routine
from test_permissions import a, admin_a, b  # noqa: F401  (fixtures)
from test_students import add  # noqa: F401  (fixture)


@pytest.fixture
def exam(client, a):  # noqa: F811
    return new_exam(client, a)


@pytest.fixture
def day(client, exam):
    return new_day(client, exam)


def board_exam(client):
    return post(client, "exams", name="Final", kind="board", start_time="10:00")


def choose(client, day, *room_ids):
    url = f"/api/exam-days/{day['id']}/rooms"
    return client.put(url, json={"room_ids": list(room_ids)})


def read(client, day):
    return client.get(f"/api/exam-days/{day['id']}").json()


def chosen(client, day):
    return [room["id"] for room in read(client, day)["rooms"] if room["is_chosen"]]


def add_benches(client, room_id, *benches):
    layout = client.get(f"/api/rooms/{room_id}/layout").json()
    layout["benches"] = [
        {"row_number": n, "column_number": 1, "seats": seats, "is_broken": broken}
        for n, (seats, broken) in enumerate(benches, start=1)
    ]
    assert client.put(f"/api/rooms/{room_id}/layout", json=layout).status_code == 200


def test_choose_rooms_and_count_seats(client, add, a, exam, day):  # noqa: F811
    second = post(client, "rooms", building_id=a["buildings"], name="102", floor=1)
    add_benches(client, a["rooms"], (3, False), (2, False), (6, True))
    new_paper(client, day, a["batches"])
    add(a["sections"], "1")

    before = read(client, day)
    assert [room["seat_count"] for room in before["rooms"]] == [5, 0]
    assert (before["room_count"], before["seat_count"]) == (0, 0)
    assert before["exam_name"] == "First Term"
    assert before["papers"][0]["batches"][0]["student_count"] == 1

    assert choose(client, day, a["rooms"], second["id"]).status_code == 204
    [entry] = routine(client, exam)
    assert (entry["room_count"], entry["seat_count"]) == (2, 5)
    # Saving replaces the earlier choice.
    assert choose(client, day, second["id"], second["id"]).status_code == 204
    assert chosen(client, day) == [second["id"]]
    assert choose(client, day).status_code == 204
    assert chosen(client, day) == []


def test_other_dates_are_left_out(client, a, exam, day):  # noqa: F811
    other = new_day(client, exam, "2027-01-06")
    new_paper(client, other, a["batches"])
    choose(client, other, a["rooms"])
    result = read(client, day)
    assert (result["papers"], result["room_count"]) == ([], 0)
    # The same room is free on another date.
    assert result["rooms"][0]["used_by"] is None
    assert choose(client, day, a["rooms"]).status_code == 204


def test_a_room_is_used_by_one_exam_per_date(client, a, exam, day):  # noqa: F811
    choose(client, day, a["rooms"])
    final = board_exam(client)
    same_date = new_day(client, final)
    [room] = [r for r in read(client, same_date)["rooms"] if r["id"] == a["rooms"]]
    assert (room["is_chosen"], room["used_by"]) == (False, "First Term")
    refused = choose(client, same_date, a["rooms"])
    assert refused.status_code == 409
    assert "B 101 is used by First Term" in refused.json()["detail"]

    # Not by moving a date either.
    later = new_day(client, final, "2027-01-06")
    assert choose(client, later, a["rooms"]).status_code == 204
    client.delete(f"/api/exam-days/{same_date['id']}")
    url = f"/api/exam-days/{later['id']}"
    assert client.patch(url, json={"held_on": "2027-01-05"}).status_code == 409
    assert client.patch(url, json={"held_on": "2027-01-07"}).status_code == 200


def test_internal_exam_only_uses_its_own_buildings(client, a, b, day):  # noqa: F811
    assert [room["id"] for room in read(client, day)["rooms"]] == [a["rooms"]]
    assert choose(client, day, a["rooms"], b["rooms"]).status_code == 400
    assert choose(client, day, 999999).status_code == 400
    assert chosen(client, day) == []

    board_day = new_day(client, board_exam(client))
    assert len(read(client, board_day)["rooms"]) == 2
    assert choose(client, board_day, a["rooms"], b["rooms"]).status_code == 204


def test_deleting(client, a, day):  # noqa: F811
    choose(client, day, a["rooms"])
    url = f"/api/rooms/{a['rooms']}"
    refused = client.delete(url)
    assert refused.status_code == 409 and "exam" in refused.json()["detail"]
    assert client.delete(f"/api/exam-days/{day['id']}").status_code == 204
    assert client.delete(url).status_code == 204


def test_faculty_admin_stays_in_own_faculty(client, admin_a, a, b, day):  # noqa: F811
    assert choose(admin_a, day, a["rooms"]).status_code == 204
    for hidden in (new_exam(client, b), board_exam(client)):
        other = new_day(client, hidden, "2027-02-01")
        assert admin_a.get(f"/api/exam-days/{other['id']}").status_code == 404
        assert choose(admin_a, other, a["rooms"]).status_code == 404
