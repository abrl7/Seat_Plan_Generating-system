"""When emails go out by themselves, and who is reminded before that.

The exam of these tests is on 5 January 2027 at 10 am, so the usual time is 8 am.
"""

import pytest
from sqlalchemy import select
from test_emails import (  # noqa: F401  (mailer and published are fixtures)
    counts,
    mailer,
    press_send,
    published,
    send_all,
    set_email,
    set_time,
    status,
)
from test_exams import new_day, new_paper, post
from test_permissions import a, admin_a, b  # noqa: F401  (fixtures)
from test_plan_changes import change, unpublish
from test_plans import day, make  # noqa: F401
from test_students import add  # noqa: F401  (fixture)

from app import worker
from app.models import Email
from app.services import email_timer


@pytest.fixture(autouse=True)
def at(db, monkeypatch):
    """Move the clock to this time in Nepal, and let the worker look at it."""

    def at(moment, run=True):
        set_time(monkeypatch, f"{moment}:00+05:45")
        if run:
            email_timer.run_timers(db)

    at("2027-01-04T12:00", run=False)
    return at


def admin_mail(db):
    query = select(Email).where(Email.student_id.is_(None)).order_by(Email.id)
    return [(email.address, email.subject.split(":")[0]) for email in db.scalars(query)]


def reminders(client):
    response = client.get("/api/reminders")
    assert response.status_code == 200, response.text
    return response.json()


def choose_time(client, day, send_at, code=204):  # noqa: F811
    response = client.put(
        f"/api/exam-days/{day['id']}/email-time", json={"send_at": send_at}
    )
    assert response.status_code == code, response.text
    return response.json()["detail"] if code != 204 else None


@pytest.mark.parametrize(
    ("start", "expected"),
    [("07:00", "05:00"), ("09:00", "07:00"), ("10:00", "08:00"), ("13:00", "08:00")],
)
def test_usual_time(client, published, start, expected):  # noqa: F811
    exam_id = published["exam_id"]
    assert client.patch(
        f"/api/exams/{exam_id}", json={"start_time": start}
    ).status_code == 200
    assert status(client, published)["send_at"] == f"2027-01-05T{expected}:00"


def test_emails_go_out_once(client, db, at, mailer, published):  # noqa: F811
    at("2027-01-05T07:59")
    assert counts(client, published) == (5, 0, 0, 0)
    assert status(client, published)["has_timer_run"] is False
    at("2027-01-05T08:00")
    assert counts(client, published) == (0, 5, 0, 0)
    send_all(db, mailer)
    at("2027-01-05T08:01")
    assert counts(client, published) == (0, 0, 5, 0)
    assert status(client, published)["has_timer_run"] is True
    assert admin_mail(db) == [] and reminders(client) == []


def test_after_the_button_only_the_rest_is_sent(client, db, at, mailer, published):  # noqa: F811
    press_send(client, published)
    send_all(db, mailer)
    set_email(client, "R6", "r6@example.com")
    mailer.sent.clear()
    at("2027-01-05T08:00")
    send_all(db, mailer)
    assert mailer.addresses == ["r6@example.com"]


def test_worker_that_starts_late(client, at, published):  # noqa: F811
    at("2027-01-05T09:30")
    assert counts(client, published) == (0, 5, 0, 0)


def test_nothing_after_the_exam_started(client, db, at, day):  # noqa: F811
    at("2027-01-05T10:00")
    assert db.scalars(select(Email)).all() == [] and reminders(client) == []


def test_reminders_until_it_is_too_late(client, db, admin_a, at, mailer, day):  # noqa: F811
    at("2027-01-04T16:59")
    assert admin_mail(db) == [] and reminders(admin_a) == []
    at("2027-01-04T17:00")
    at("2027-01-04T17:01")
    [(address, start)] = admin_mail(db)  # only one, although it looked twice
    assert start == "Reminder"
    [reminder] = reminders(admin_a)
    assert reminder["problem"] == "There is no seat plan yet."
    assert (reminder["send_at"], reminder["is_late"]) == ("2027-01-05T08:00:00", False)
    send_all(db, mailer)

    make(client, day)
    at("2027-01-05T07:00")
    assert [start for _, start in admin_mail(db)] == ["Reminder", "Urgent"]
    assert "not published" in reminders(admin_a)[0]["problem"]
    send_all(db, mailer)

    at("2027-01-05T08:00")
    assert [start for _, start in admin_mail(db)][-1] == "No emails sent"
    assert reminders(admin_a)[0]["is_late"] is True
    send_all(db, mailer)
    assert set(mailer.addresses) == {address}

    # Published too late. The timer doesn't act again: an admin decides.
    change(client, day, "publish")
    set_email(client, "R1", "r1@example.com")
    at("2027-01-05T08:30")
    assert "were not sent" in reminders(admin_a)[0]["problem"]
    assert press_send(client, day) == 1
    assert reminders(admin_a) == []


def test_outdated_plan_is_not_sent(client, db, add, a, at, published):  # noqa: F811
    add(a["sections"], "R9", email="r9@example.com")
    at("2027-01-05T08:00")
    assert counts(client, published)[1] == 0
    [email] = db.scalars(select(Email))
    assert email.student_id is None and "out of date" in email.body


def test_ready_plan_needs_no_reminder(client, db, at, published):  # noqa: F811
    at("2027-01-04T17:00")
    at("2027-01-05T07:00")
    assert admin_mail(db) == []


def test_reminder_says_what_to_do(client, db, admin_a, at, day):  # noqa: F811
    at("2027-01-04T17:00")
    [email] = db.scalars(select(Email))
    assert email.subject == "Reminder: First Term, Tuesday, 5 January 2027"
    for text in ("no seat plan", "Tuesday, 5 January 2027 at 08:00 AM", "10:00 AM"):
        assert text in email.body


def test_who_is_reminded(client, db, super_admin, admin_a, a, at, day):  # noqa: F811
    exam = post(client, "exams", name="Final", kind="board", start_time="11:00")
    board = new_day(client, exam, "2027-01-05")
    batch = post(client, "batches", course_id=a["courses"], intake_year=2020)["id"]
    new_paper(client, board, batch)
    at("2027-01-04T17:00")
    query = select(Email.exam_day_id, Email.address)
    found = dict(db.execute(query).all())
    assert found[board["id"]] == super_admin.email
    assert found[day["id"]] != super_admin.email
    assert [r["exam_day_id"] for r in reminders(client)] == [board["id"]]
    assert [r["exam_day_id"] for r in reminders(admin_a)] == [day["id"]]


def test_super_admin_stands_in(client, db, super_admin, at, day):  # noqa: F811
    at("2027-01-04T17:00")  # faculty A has no admin here
    assert admin_mail(db) == [(super_admin.email, "Reminder")]
    assert len(reminders(client)) == 1


def test_date_without_papers_is_ignored(client, db, a, at, day):  # noqa: F811
    assert client.delete(f"/api/papers/{day['paper']['id']}").status_code == 204
    at("2027-01-05T08:00")
    assert admin_mail(db) == [] and reminders(client) == []


def test_choose_another_time(client, at, published):  # noqa: F811
    choose_time(client, published, "2027-01-05T09:30")
    at("2027-01-05T09:29")
    assert counts(client, published)[1] == 0
    at("2027-01-05T09:30")
    assert counts(client, published)[1] == 5


def test_change_of_time_starts_again(client, at, day):  # noqa: F811
    at("2027-01-05T08:00")
    make(client, day)
    set_email(client, "R1", "r1@example.com")
    change(client, day, "publish")
    choose_time(client, day, "2027-01-05T09:00")
    assert status(client, day)["has_timer_run"] is False
    at("2027-01-05T09:00")
    assert counts(client, day) == (0, 1, 0, 0)


def test_back_to_the_usual_time(client, published):  # noqa: F811
    choose_time(client, published, "2027-01-04T18:00")
    assert status(client, published)["send_at"] == "2027-01-04T18:00:00"
    choose_time(client, published, None)
    now = status(client, published)
    assert now["send_at"] == now["usual_time"] == "2027-01-05T08:00:00"


def test_impossible_times(client, published):  # noqa: F811
    assert "passed" in choose_time(client, published, "2027-01-04T11:00", 400)
    assert "before the exam" in choose_time(client, published, "2027-01-05T10:00", 400)
    choose_time(client, published, "2027-01-05T09:00+05:45", 422)


def test_not_too_early(client, at, published):  # noqa: F811
    at("2026-12-20T12:00", run=False)
    assert "7 days" in choose_time(client, published, "2026-12-28T12:00", 400)


def test_moving_the_date_forgets_the_time(client, published):  # noqa: F811
    choose_time(client, published, "2027-01-05T09:30")
    unpublish(client, published)
    path = f"/api/exam-days/{published['id']}"
    assert client.patch(path, json={"held_on": "2027-01-06"}).status_code == 200
    change(client, published, "publish")
    assert status(client, published)["send_at"] == "2027-01-06T08:00:00"


def test_worker_not_running(client, db, at, published):  # noqa: F811
    at("2027-01-04T18:00", run=False)
    assert "not running" in reminders(client)[0]["problem"]
    worker.report(db, None)
    assert reminders(client) == []


def test_one_broken_date_does_not_stop_others(client, db, a, at, monkeypatch, published):  # noqa: F811
    exam = post(client, "exams", name="Other", start_time="09:59", faculty_id=a["faculties"])
    broken = new_day(client, exam, "2027-01-05")
    batch = post(client, "batches", course_id=a["courses"], intake_year=2020)["id"]
    new_paper(client, broken, batch)
    run_stage = email_timer._run_stage

    def fail_for_one(db, day_id):
        if day_id == broken["id"]:
            raise RuntimeError("bug")
        run_stage(db, day_id)

    monkeypatch.setattr(email_timer, "_run_stage", fail_for_one)
    at("2027-01-05T08:00")
    assert counts(client, published)[1] == 5


def test_reminders_overtake_students(client, db, a, at, mailer, published):  # noqa: F811
    press_send(client, published)
    exam = post(client, "exams", name="Final", kind="board", start_time="10:00")
    board = new_day(client, exam, "2027-01-05")
    batch = post(client, "batches", course_id=a["courses"], intake_year=2020)["id"]
    new_paper(client, board, batch)
    at("2027-01-04T17:00")
    worker.send_next(db, mailer)
    assert mailer.sent[0][1].startswith("Reminder")


def test_other_faculties_stay_hidden(client, admin_a, b, at):  # noqa: F811
    exam = post(client, "exams", name="B", start_time="10:00", faculty_id=b["faculties"])
    other = new_day(client, exam, "2027-01-05")
    new_paper(client, other, b["batches"])
    at("2027-01-04T17:00")
    assert reminders(admin_a) == []
    choose_time(admin_a, other, "2027-01-05T07:00", 404)
