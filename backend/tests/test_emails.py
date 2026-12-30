"""The queue of emails, the worker, and what the emails say."""

import smtplib
from email import message_from_bytes, policy

import pytest
from pydantic import ValidationError
from sqlalchemy import select
from test_exam_rooms import board_exam
from test_exams import new_day, new_exam
from test_permissions import a, admin_a, b  # noqa: F401  (fixtures)
from test_plan_changes import change, move, student_id, unpublish
from test_plans import day, make  # noqa: F401
from test_students import add  # noqa: F401  (fixture)

from app import clock, worker
from app.config import Settings, settings
from app.models import Email
from app.services import mailer as mailers
from app.services.mailer import EmailRefused, FileMailer, MailerProblem, SmtpMailer


class FakeMailer:
    """Remembers emails instead of sending them, and can fail on purpose."""

    def __init__(self):
        self.sent = []
        self.errors = {}

    def send(self, email):
        if error := self.errors.get(email.address):
            raise error
        self.sent.append((email.address, email.subject, email.body))

    @property
    def addresses(self):
        return [address for address, _, _ in self.sent]


@pytest.fixture
def mailer():
    return FakeMailer()


@pytest.fixture(autouse=True)
def before_the_exam(monkeypatch):
    """These tests also pass after the exam's date, 5 January 2027."""
    set_time(monkeypatch, "2027-01-04T12:00:00+05:45")


def set_time(monkeypatch, moment):
    monkeypatch.setattr(clock, "now", lambda: clock.datetime.fromisoformat(moment))


def set_email(client, roll_number, email):
    path = f"/api/students/{student_id(client, roll_number)}"
    response = client.patch(path, json={"email": email})
    assert response.status_code == 200, response.text


@pytest.fixture
def published(client, day):  # noqa: F811
    """R1 to R5 have an address, R6 has none."""
    for number in range(1, 6):
        set_email(client, f"R{number}", f"r{number}@example.com")
    make(client, day)
    change(client, day, "publish")
    return day


def emails_url(day):  # noqa: F811
    return f"/api/exam-days/{day['id']}/emails"


def status(client, day):  # noqa: F811
    response = client.get(emails_url(day))
    assert response.status_code == 200, response.text
    return response.json()


def counts(client, day):  # noqa: F811
    now = status(client, day)
    return now["to_send"], now["waiting"], now["sent"], len(now["failed"])


def press_send(client, day, code=202):  # noqa: F811
    response = client.post(emails_url(day))
    assert response.status_code == code, response.text
    return response.json()["queued" if code == 202 else "detail"]


def send_all(db, mailer):
    while worker.send_next(db, mailer):
        pass


def test_send_once(client, db, mailer, published):
    assert counts(client, published) == (5, 0, 0, 0)
    assert [s["roll_number"] for s in status(client, published)["no_address"]] == ["R6"]
    assert press_send(client, published) == 5
    assert press_send(client, published) == 0  # already waiting
    assert counts(client, published) == (0, 5, 0, 0)
    send_all(db, mailer)
    assert sorted(mailer.addresses) == [f"r{n}@example.com" for n in range(1, 6)]
    assert counts(client, published) == (0, 0, 5, 0)
    assert press_send(client, published) == 0


def test_what_the_email_says(client, db, mailer, published):
    press_send(client, published)
    send_all(db, mailer)
    [(subject, body)] = [(s, b) for address, s, b in mailer.sent if address == "r3@example.com"]
    assert subject == "Your exam seat: First Term, Tuesday, 5 January 2027"
    for text in ("Dear Ram Sharma", "Maths", "10:00 AM", "101", "Bench:     D1", "R3"):
        assert text in body
    assert "R2" not in body


def test_only_published_and_current_plans(client, add, a, day):  # noqa: F811
    press_send(client, day, 404)
    make(client, day)
    assert "Publish" in press_send(client, day, 409)
    change(client, day, "publish")
    add(a["sections"], "R9", email="r9@example.com")
    assert "out of date" in press_send(client, day, 409)


def test_only_changed_seats_get_a_new_email(client, db, a, mailer, published):  # noqa: F811
    press_send(client, published)
    send_all(db, mailer)
    mailer.sent.clear()
    unpublish(client, published)
    move(client, published, "R1", a["rooms"], 1, 2)
    change(client, published, "publish")
    assert counts(client, published) == (1, 0, 4, 0)
    assert press_send(client, published) == 1
    send_all(db, mailer)
    [(address, subject, body)] = mailer.sent
    assert address == "r1@example.com" and subject.startswith("Changed exam details")
    assert "not our earlier email" in " ".join(body.split())
    # Moving back is a change too, compared with the last thing they were told.
    unpublish(client, published)
    move(client, published, "R1", a["rooms"], 1, 1)
    change(client, published, "publish")
    assert counts(client, published) == (1, 0, 4, 0)


def test_unpublishing_stops_waiting_emails(client, db, mailer, published):
    press_send(client, published)
    assert worker.send_next(db, mailer)
    unpublish(client, published)
    send_all(db, mailer)
    assert len(mailer.sent) == 1
    change(client, published, "publish")
    assert counts(client, published) == (4, 0, 1, 0)
    assert press_send(client, published) == 4
    send_all(db, mailer)
    assert len(set(mailer.addresses)) == len(mailer.sent) == 5


def test_corrected_address(client, db, mailer, published):
    press_send(client, published)
    send_all(db, mailer)
    set_email(client, "R1", "new@example.com")
    set_email(client, "R6", "r6@example.com")
    assert press_send(client, published) == 2
    mailer.sent.clear()
    send_all(db, mailer)
    assert sorted(mailer.addresses) == ["new@example.com", "r6@example.com"]
    # For this address it is the first email, so nothing "changed".
    assert all(subject.startswith("Your exam seat") for _, subject, _ in mailer.sent)


def test_refused_address_and_retry(client, db, mailer, published):
    mailer.errors["r2@example.com"] = EmailRefused("550 no such user", is_final=True)
    press_send(client, published)
    send_all(db, mailer)
    assert counts(client, published) == (0, 0, 4, 1)
    [failed] = status(client, published)["failed"]
    assert (failed["roll_number"], failed["error"]) == ("R2", "550 no such user")
    mailer.errors.clear()
    assert press_send(client, published) == 1
    send_all(db, mailer)
    assert counts(client, published) == (0, 0, 5, 0)


def test_temporary_refusal_is_tried_three_times(client, db, mailer, monkeypatch, published):
    mailer.errors["r2@example.com"] = EmailRefused("450 busy", is_final=False)
    press_send(client, published)
    for minute, expected in ((0, (0, 1, 4, 0)), (6, (0, 1, 4, 0)), (12, (0, 0, 4, 1))):
        set_time(monkeypatch, f"2027-01-04T12:{minute:02}:00+05:45")
        send_all(db, mailer)
        assert counts(client, published) == expected


def test_mail_server_problem_costs_no_attempt(client, db, mailer, published):
    press_send(client, published)
    first = db.scalar(select(Email).order_by(Email.id))
    mailer.errors = {first.address: MailerProblem("wrong password")}
    with pytest.raises(MailerProblem):
        worker.send_next(db, mailer)
    db.refresh(first)
    assert (first.status, first.attempts) == ("waiting", 0)


def test_unexpected_error_stops_only_one_email(client, db, mailer, published):
    mailer.errors["r2@example.com"] = RuntimeError("bug")
    press_send(client, published)
    send_all(db, mailer)
    assert counts(client, published) == (0, 0, 4, 1)


def test_worker_that_crashed(client, db, mailer, monkeypatch, published):
    press_send(client, published)
    # It took an email and then died, so the email stays "sending".
    worker._claim(db)
    send_all(db, mailer)
    assert len(mailer.sent) == 4
    assert counts(client, published) == (0, 1, 4, 0)
    set_time(monkeypatch, "2027-01-04T12:11:00+05:45")
    send_all(db, mailer)
    assert len(set(mailer.addresses)) == len(mailer.sent) == 5


def test_no_emails_after_the_exam_started(client, db, mailer, monkeypatch, published):
    press_send(client, published)
    set_time(monkeypatch, "2027-01-05T10:00:00+05:45")
    send_all(db, mailer)
    assert mailer.sent == []
    assert status(client, published)["has_started"] is True
    assert "started" in press_send(client, published, 409)


def test_a_trial_run_does_not_count(client, db, mailer, monkeypatch, published):
    press_send(client, published)
    send_all(db, mailer)
    monkeypatch.setattr(settings, "email_host", "smtp.example.com")
    monkeypatch.setattr(settings, "email_send_to_students", True)
    assert status(client, published)["mode"] == "students"
    assert counts(client, published) == (5, 0, 0, 0)


def test_worker_status(client, db, monkeypatch, published):
    assert status(client, published)["is_worker_running"] is False
    worker.report(db, "wrong password")
    now = status(client, published)
    assert (now["is_worker_running"], now["worker_problem"]) == (True, "wrong password")
    monkeypatch.setattr(settings, "email_host", "smtp.example.com")
    assert "Restart" in status(client, published)["worker_problem"]
    set_time(monkeypatch, "2027-01-04T12:02:00+05:45")
    assert status(client, published)["is_worker_running"] is False


def test_faculty_admin_stays_in_own_faculty(client, admin_a, a, b, published):  # noqa: F811
    assert admin_a.get(emails_url(published)).status_code == 200
    for hidden in (new_exam(client, b), board_exam(client)):
        other = new_day(client, hidden, "2027-02-01")
        assert admin_a.get(emails_url(other)).status_code == 404
        assert admin_a.post(emails_url(other)).status_code == 404


def test_printing_does_not_return_addresses(client, published):
    text = client.get(f"/api/exam-days/{published['id']}/plan/print").text
    assert "example.com" not in text


# Mail server and settings


def make_settings(**changes):
    values = {
        "db_password": "x",
        "email_host": "smtp.example.com",
        "email_user": "exams@example.com",
        "email_password": "secret",
        "email_from": "exams@example.com",
        "email_test_address": "me@example.com",
    }
    return Settings(_env_file=None, **values | changes)


def make_email(**changes):
    values = {"id": 1, "plan_version": "v", "address": "r1@example.com"}
    return Email(**values | {"subject": "Your exam seat", "body": "Dear सीता,\n"} | changes)


def test_real_students_need_a_second_setting():
    message = mailers.build_message(make_email(), make_settings())
    assert message["To"] == "me@example.com" and "r1@example.com" in message["Subject"]
    message = mailers.build_message(make_email(), make_settings(email_send_to_students=True))
    assert message["To"] == "r1@example.com"


def test_incomplete_settings_are_refused():
    with pytest.raises(ValidationError, match="EMAIL_TEST_ADDRESS"):
        make_settings(email_test_address=None)
    with pytest.raises(ValidationError, match="EMAIL_PASSWORD"):
        make_settings(email_password=None)


def test_files(tmp_path):
    FileMailer(make_settings(email_host=None), tmp_path / "outbox").send(make_email())
    [file] = (tmp_path / "outbox").iterdir()
    message = message_from_bytes(file.read_bytes(), policy=policy.default)
    assert message.get_content() == "Dear सीता,\n"
    assert message["To"] == "r1@example.com"


class FakeServer:
    def __init__(self, error):
        self.error = error

    def send_message(self, message):
        raise self.error

    def quit(self):
        pass


@pytest.mark.parametrize(
    ("error", "expected", "is_final"),
    [
        (smtplib.SMTPRecipientsRefused({"r": (550, b"no such user")}), EmailRefused, True),
        (smtplib.SMTPRecipientsRefused({"r": (450, b"busy")}), EmailRefused, False),
        (smtplib.SMTPDataError(550, b"5.4.5 Daily limit exceeded"), MailerProblem, None),
        (smtplib.SMTPAuthenticationError(535, b"bad login"), MailerProblem, None),
        (smtplib.SMTPServerDisconnected("gone"), MailerProblem, None),
        (TimeoutError("slow"), MailerProblem, None),
    ],
)
def test_mail_server_errors(error, expected, is_final):
    mailer = SmtpMailer(make_settings())
    mailer.server = FakeServer(error)
    with pytest.raises(expected) as caught:
        mailer.send(make_email())
    if is_final is not None:
        assert caught.value.is_final is is_final
    # After a problem with the connection, the next email needs a new one.
    assert (mailer.server is None) is (expected is MailerProblem)
