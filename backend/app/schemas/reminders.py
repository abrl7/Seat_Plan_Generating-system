"""What the API returns as reminders for an admin."""

from datetime import date, datetime

from pydantic import BaseModel


class Reminder(BaseModel):
    exam_day_id: int
    exam_name: str
    held_on: date
    send_at: datetime  # at the university, without a time zone
    is_late: bool
    problem: str
