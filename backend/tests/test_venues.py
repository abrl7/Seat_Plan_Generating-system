import pytest


def create(client, path, **data):
    response = client.post(f"/api/{path}", json=data)
    assert response.status_code == 201, response.text
    return response.json()


@pytest.fixture
def faculty(client):
    return create(client, "faculties", name="Engineering", code="ENG")


@pytest.fixture
def building(client, faculty):
    return create(
        client, "buildings", faculty_id=faculty["id"], name="Block A", code="a"
    )


@pytest.fixture
def room(client, building):
    return create(client, "rooms", building_id=building["id"], name=" 101 ", floor=1)


def test_create_cleans_up_text(building, room):
    assert building["code"] == "A"
    assert room["name"] == "101"


def test_ground_floor_and_basement_are_allowed(client, building):
    create(client, "rooms", building_id=building["id"], name="G1", floor=0)
    create(client, "rooms", building_id=building["id"], name="B1", floor=-1)


@pytest.mark.parametrize(
    "data", [{"name": "", "floor": 1}, {"name": "1", "floor": 101}, {"name": "1"}]
)
def test_invalid_room_is_rejected(client, building, data):
    response = client.post("/api/rooms", json={"building_id": building["id"], **data})
    assert response.status_code == 422


def test_duplicates_are_refused_only_inside_the_same_parent(
    client, faculty, building, room
):
    same_code = {"faculty_id": faculty["id"], "name": "Other", "code": "A"}
    assert client.post("/api/buildings", json=same_code).status_code == 409
    same_room = {"building_id": building["id"], "name": "101", "floor": 2}
    assert client.post("/api/rooms", json=same_room).status_code == 409

    other = create(
        client, "buildings", faculty_id=faculty["id"], name="Block B", code="B"
    )
    create(client, "rooms", building_id=other["id"], name="101", floor=1)


def test_parent_must_exist(client):
    building = {"faculty_id": 999999, "name": "X", "code": "X"}
    assert client.post("/api/buildings", json=building).status_code == 404
    room = {"building_id": 999999, "name": "X", "floor": 0}
    assert client.post("/api/rooms", json=room).status_code == 404


def test_update_room(client, room):
    response = client.patch(f"/api/rooms/{room['id']}", json={"floor": 3})
    assert response.json() == {**room, "floor": 3}


def test_deleting_works_only_from_the_bottom_up(client, faculty, building, room):
    urls = [
        f"/api/rooms/{room['id']}",
        f"/api/buildings/{building['id']}",
        f"/api/faculties/{faculty['id']}",
    ]
    assert client.delete(urls[2]).status_code == 409
    assert client.delete(urls[1]).status_code == 409
    for url in urls:
        assert client.delete(url).status_code == 204
