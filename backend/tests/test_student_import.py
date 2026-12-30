"""The batch in these tests has two sections, A and B."""

import pytest
from test_permissions import a, admin_a, b  # noqa: F401  (fixtures)
from test_students import add, rolls  # noqa: F401  (fixtures)

HEADINGS = "roll_number,full_name,email,section\n"


@pytest.fixture
def send(client, a):  # noqa: F811
    def send(text, save=True, client=client, batch_id=a["batches"]):
        return client.post(
            f"/api/batches/{batch_id}/import-students",
            json={"csv_text": text, "save": save},
        )

    return send


@pytest.fixture
def run(send):
    def run(rows, save=True, headings=HEADINGS):
        response = send(headings + rows, save)
        assert response.status_code == 200, response.text
        return response.json()

    return run


def messages(report):
    return [(error["row"], error["message"]) for error in report["errors"]]


def students(client):
    return {
        student["roll_number"]: student
        for student in client.get("/api/students").json()["items"]
    }


def test_preview_saves_nothing_and_matches_the_import(client, run):
    rows = "007,Ram Sharma,Ram@Example.com,a\n8,Sita Rai,,B\n"
    preview = run(rows, save=False)
    assert preview["saved"] is False
    assert [student["section_name"] for student in preview["new"]] == ["A", "B"]
    assert students(client) == {}

    assert run(rows) == {**preview, "saved": True}
    saved = students(client)
    assert saved["007"]["email"] == "ram@example.com"
    assert (saved["8"]["email"], saved["8"]["section_name"]) == (None, "B")


def test_importing_twice_changes_nothing(client, run):
    rows = "1,Ram,ram@example.com,A\n2,Sita,,B\n"
    run(rows)
    before = students(client)
    again = run(rows)
    assert (again["new"], again["changed"], again["unchanged"]) == ([], [], 2)
    assert students(client) == before


def test_existing_students_are_updated(client, run):
    run("1,Ram,ram@example.com,A\n2,Sita,,A\n3,Hari,,A\n")
    left = students(client)["1"]["id"]
    client.patch(f"/api/students/{left}", json={"is_active": False})

    report = run("1,Ram Sharma,new@example.com,B\n2,Sita,,A\n")
    assert report["unchanged"] == 1
    assert report["changed"][0]["changes"] == [
        {"field": "name", "old": "Ram", "new": "Ram Sharma"},
        {"field": "email", "old": "ram@example.com", "new": "new@example.com"},
        {"field": "section", "old": "A", "new": "B"},
    ]
    after = students(client)
    assert after["1"]["section_name"] == "B"
    assert after["1"]["is_active"] is False  # an import doesn't bring them back
    assert "3" in after  # missing from the file, but not deleted


def test_empty_cells_and_missing_columns_erase_nothing(client, run):
    run("1,Ram,ram@example.com,B\n")
    assert run("1,Ram,,\n")["unchanged"] == 1
    assert run("1,Ram\n", headings="Roll No.,Name\n")["unchanged"] == 1
    assert students(client)["1"]["email"] == "ram@example.com"


def test_one_bad_row_stops_the_whole_import(client, run):
    report = run("1,Ram,,A\n2,Sita,,C\n")
    assert report["saved"] is False
    assert messages(report) == [
        (3, 'Section "C" doesn\'t exist in this batch. It has: A, B.')
    ]
    assert students(client) == {}


@pytest.mark.parametrize(
    ("rows", "row", "part"),
    [
        (",Ram,,A", 2, "roll number is missing"),
        ("1 2,Ram,,A", 2, "without spaces"),
        ("2.02E+11,Ram,,A", 2, "Excel shortened"),
        ("1,,,A", 2, "name is missing"),
        (f"1,{'x' * 121},,A", 2, "longer than 120"),
        ("1,Ram,ram@,A", 2, "not a valid email"),
        ("1,Ram,,!", 2, "not a valid section"),
        ("1,Ram,,", 2, "section is missing"),
        ("1,Sharma, Ram,,A", 2, "extra comma"),
        ("bce-1,Ram,,A\nBCE-1,Sita,,A", 3, "Same roll number as row 2"),
        ("1,Ram,x@example.com,A\n2,Sita,X@example.com,A", 3, "Same email as row 2"),
        # Empty rows still count, so the numbers match the ones in Excel.
        ("1,Ram,,A\n\n,,,\n2,,,A", 5, "name is missing"),
    ],
)
def test_problems_are_explained(client, run, rows, row, part):
    [(found_row, message)] = messages(run(rows))
    assert found_row == row
    assert part in message
    assert students(client) == {}


def test_students_of_other_batches_are_refused(run, add, b):  # noqa: F811
    add(b["sections"], "B1", email="b@example.com")
    report = run("B1,Ram,,A\n2,Sita,b@example.com,A\n")
    assert messages(report) == [
        (2, "B1 is already in another batch."),
        (3, "Another student already has the email b@example.com."),
    ]


def test_students_can_swap_emails(client, run):
    run("1,Ram,one@example.com,A\n2,Sita,two@example.com,A\n")
    # The second student still has this email, so the first can't take it.
    assert messages(run("1,Ram,two@example.com,A\n2,Sita,,A\n"))[0][0] == 2
    assert run("1,Ram,two@example.com,A\n2,Sita,one@example.com,A\n")["saved"]
    after = students(client)
    assert after["1"]["email"] == "two@example.com"
    assert after["2"]["email"] == "one@example.com"


def test_section_can_be_left_out_when_there_is_only_one(client, a, run):  # noqa: F811
    client.delete(f"/api/sections/{a['sections']}")
    report = run("1,Ram\n", headings="roll_number,full_name\n")
    assert report["new"][0]["section_name"] == "A"


@pytest.mark.parametrize(
    "text",
    [
        "\ufeffRoll No.,Student Name,E-mail,SECTION\r\n1,राम,,A\r\n",
        "roll_number;full_name;email;section\n1;राम;;A\n",
        "roll\tname\tsection\n1\tराम\tA",
        'S.N.,Name,Roll Number,Section\n1,"राम",1,A\n',
    ],
)
def test_other_kinds_of_csv(client, send, text):
    assert send(text).json()["saved"] is True
    assert students(client)["1"]["full_name"] == "राम"


def test_unused_columns_are_reported(run):
    report = run("1,Ram,x,A\n", headings="roll_number,name,emial,section\n")
    assert report["ignored_columns"] == ["emial"]


@pytest.mark.parametrize(
    ("text", "part"),
    [
        ("", "empty"),
        (" \n\n", "empty"),
        (",,\n", "empty"),
        ("PK\x03\x04\x00", "not a CSV"),
        ("full_name,section\nRam,A", '"roll_number" column'),
        ("roll,name,full_name\n1,Ram,Ram", "Two columns"),
        (HEADINGS, "no students"),
        (HEADINGS + '1,"Ram,,A\n2,Sita,,A', "quotation mark"),
        (HEADINGS + "1,Ram,,A\n" * 2001, "at most 2000"),
    ],
)
def test_unusable_files(send, text, part):
    response = send(text)
    assert response.status_code == 400
    assert part in response.json()["detail"]


def test_only_in_own_faculty(client, admin_a, send, a, b):  # noqa: F811
    text = HEADINGS + "1,Ram,,A\n"
    assert send(text, client=admin_a, batch_id=b["batches"]).status_code == 404
    assert students(client) == {}
    assert send(text, client=admin_a, batch_id=a["batches"]).status_code == 200
