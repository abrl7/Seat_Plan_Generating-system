"""Printing and exporting published plans."""

from io import BytesIO

import pytest
from openpyxl import load_workbook
from test_exam_rooms import add_benches, board_exam, choose
from test_exams import new_day, new_exam, post
from test_permissions import a, admin_a, b  # noqa: F401  (fixtures)
from test_plan_changes import change, unpublish
from test_plans import day, make, url  # noqa: F401
from test_students import add  # noqa: F401  (fixture)


@pytest.fixture
def published(client, day):  # noqa: F811
    make(client, day)
    change(client, day, "publish")
    return day


def read_print(client, day):  # noqa: F811
    response = client.get(f"{url(day)}/print")
    assert response.status_code == 200, response.text
    return response.json()


def read_sheets(client, day):  # noqa: F811
    response = client.get(f"{url(day)}/excel")
    assert response.status_code == 200, response.text
    assert 'filename="seat-plan-2027-01-05.xlsx"' in response.headers["content-disposition"]
    return load_workbook(BytesIO(response.content))


def test_print_data(client, a, published):  # noqa: F811
    data = read_print(client, published)
    assert (data["exam_name"], data["held_on"]) == ("First Term", "2027-01-05")
    assert data["exam_id"] == published["exam_id"]
    assert data["start_time"] == "10:00:00"
    assert data["is_outdated"] is False
    [room] = data["rooms"]
    assert (room["name"], len(room["benches"])) == ("101", 4)
    assert [seat["roll_number"] for seat in room["seats"]] == [f"R{n}" for n in range(1, 7)]
    assert (room["seats"][2]["bench"], room["seats"][2]["seat_number"]) == ("D1", 1)


def test_only_published_plans(client, day):  # noqa: F811
    for kind in ("print", "excel"):
        assert client.get(f"{url(day)}/{kind}").status_code == 404
    make(client, day)
    for kind in ("print", "excel"):
        refused = client.get(f"{url(day)}/{kind}")
        assert refused.status_code == 409 and "Publish" in refused.json()["detail"]
    change(client, day, "publish")
    assert client.get(f"{url(day)}/excel").status_code == 200
    unpublish(client, day)
    assert client.get(f"{url(day)}/excel").status_code == 409


def test_late_students_make_a_printed_plan_outdated(client, add, a, published):  # noqa: F811
    add(a["sections"], "R0")
    data = read_print(client, published)
    assert data["is_outdated"] is True
    assert len(data["rooms"][0]["seats"]) == 6


def test_empty_rooms_are_left_out(client, a, day):  # noqa: F811
    other = post(client, "rooms", building_id=a["buildings"], name="102", floor=1)["id"]
    add_benches(client, other, (1, False))
    choose(client, day, a["rooms"], other)
    make(client, day)
    change(client, day, "publish")
    assert [room["name"] for room in read_print(client, day)["rooms"]] == ["101"]


def test_excel(client, published):
    book = read_sheets(client, published)
    assert book.sheetnames == ["Students", "Rooms"]
    rows = list(book["Students"].values)
    assert rows[0][:3] == ("Roll number", "Name", "Course")
    assert len(rows) == 7
    assert rows[3][0] == "R3" and rows[3][-3:] == ("101", "D1", 1)
    rooms = list(book["Rooms"].values)
    assert rooms[0] == ("Building", "Room", "Floor", "Maths", "Students")
    assert rooms[1][1:] == ("101", rooms[1][2], 6, 6)


def test_excel_keeps_text_as_text(client, add, a, day):  # noqa: F811
    assert add(a["sections"], "007", full_name="=1+1").status_code == 201
    make(client, day)
    change(client, day, "publish")
    sheet = read_sheets(client, day)["Students"]
    roll_number, name = sheet["A2"], sheet["B2"]
    assert (roll_number.value, roll_number.number_format) == ("007", "@")
    # "s" is text. A formula would be "f".
    assert (name.value, name.data_type) == ("=1+1", "s")


def test_faculty_admin_stays_in_own_faculty(client, admin_a, a, b, published):  # noqa: F811
    assert admin_a.get(f"{url(published)}/print").status_code == 200
    for hidden in (new_exam(client, b), board_exam(client)):
        other = new_day(client, hidden, "2027-02-01")
        for kind in ("print", "excel"):
            assert admin_a.get(f"{url(other)}/{kind}").status_code == 404
