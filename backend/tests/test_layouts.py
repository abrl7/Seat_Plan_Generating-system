import pytest
from sqlalchemy import func, select

from app.models import Bench
from app.services.layouts import label_benches


def create(client, path, **data):
    response = client.post(f"/api/{path}", json=data)
    assert response.status_code == 201, response.text
    return response.json()["id"]


@pytest.fixture
def room_url(client):
    faculty = create(client, "faculties", name="Engineering", code="ENG")
    building = create(client, "buildings", faculty_id=faculty, name="A", code="A")
    room = create(client, "rooms", building_id=building, name="101", floor=1)
    return f"/api/rooms/{room}"


def bench(row, column, seats=3, is_broken=False):
    return {
        "row_number": row,
        "column_number": column,
        "seats": seats,
        "is_broken": is_broken,
    }


def save(client, room_url, version, *benches):
    return client.put(
        f"{room_url}/layout", json={"version": version, "benches": benches}
    )


def test_new_room_has_an_empty_layout(client, room_url):
    layout = client.get(f"{room_url}/layout").json()
    assert layout == {"version": 0, "benches": []}


def test_save_and_read_mixed_benches(client, room_url):
    mixed = [bench(1, 1, 3), bench(1, 2, 2), bench(1, 4, 1), bench(2, 1, 6, True)]
    saved = save(client, room_url, 0, *reversed(mixed))
    assert saved.status_code == 200
    assert saved.json() == {"version": 1, "benches": mixed}
    assert client.get(f"{room_url}/layout").json() == saved.json()


def test_saving_replaces_the_old_layout(client, room_url):
    save(client, room_url, 0, bench(1, 1), bench(1, 2))
    assert save(client, room_url, 1, bench(1, 1, 2)).json()["benches"] == [
        bench(1, 1, 2)
    ]
    assert save(client, room_url, 2).json() == {"version": 3, "benches": []}


def test_an_outdated_save_is_refused_and_changes_nothing(client, room_url):
    first = save(client, room_url, 0, bench(1, 1)).json()
    assert save(client, room_url, 0, bench(5, 5)).status_code == 409
    assert client.get(f"{room_url}/layout").json() == first


def test_two_benches_in_one_position_are_refused(client, room_url):
    first = save(client, room_url, 0, bench(1, 1)).json()
    response = save(client, room_url, 1, bench(2, 2), bench(2, 2, 1))
    assert response.status_code == 409
    assert response.json()["detail"] == "Two benches are in the same position."
    assert client.get(f"{room_url}/layout").json() == first


@pytest.mark.parametrize(
    "bad", [bench(0, 1), bench(31, 1), bench(1, 21), bench(1, 1, 0), bench(1, 1, 7)]
)
def test_values_outside_the_limits_are_rejected(client, room_url, bad):
    assert save(client, room_url, 0, bad).status_code == 422


def test_deleting_a_room_deletes_its_benches(client, room_url, db):
    save(client, room_url, 0, bench(1, 1))
    assert client.delete(room_url).status_code == 204
    assert db.scalar(select(func.count()).select_from(Bench)) == 0


def test_bench_labels_skip_gaps_and_empty_rows():
    """The same example as in the frontend's layout.test.js."""
    positions = [(1, 1), (1, 3), (3, 2), (3, 3)]
    benches = [{"row_number": row, "column_number": column} for row, column in positions]
    assert list(label_benches(benches).values()) == ["A1", "A2", "B1", "B2"]
    rows = [{"row_number": row, "column_number": 1} for row in range(1, 28)]
    assert label_benches(rows)[27, 1] == "AA1"
