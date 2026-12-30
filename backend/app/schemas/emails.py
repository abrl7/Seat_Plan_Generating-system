"""What the API returns about emails to students."""

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, NaiveDatetime

from app.schemas.common import RequestModel


class EmailStudent(BaseModel):
    student_id: int
    roll_number: str
    full_name: str
    room: str
    address: str | None
    error: str | None


class EmailStatus(BaseModel):
    exam_id: int
    exam_name: str
    held_on: date
    # Where emails go: into files, all to one test address, or to the students.
    mode: Literal["files", "test", "students"]
    test_address: str | None
    is_worker_running: bool
    worker_problem: str | None
    has_started: bool  # the exam, after which emails are useless
    is_outdated: bool

    # Both at the university, without a time zone.
    send_at: datetime
    usual_time: datetime
    has_timer_run: bool

    # Every student of the plan is counted in exactly one of these.
    to_send: int
    waiting: int
    sent: int
    failed: list[EmailStudent]
    no_address: list[EmailStudent]


class EmailsQueued(BaseModel):
    queued: int


class EmailTimeUpdate(RequestModel):
    """The time at the university. Null means the usual time."""

    send_at: NaiveDatetime | None
