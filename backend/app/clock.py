"""The time at the university.

Exam dates and times are stored without a time zone, as they are printed in a
routine. This is the one place that says which time zone they mean.
"""

from datetime import date, datetime, time

from app.config import settings


def now() -> datetime:
    return datetime.now(settings.time_zone)


def exam_start(held_on: date, start_time: time) -> datetime:
    return datetime.combine(held_on, start_time, tzinfo=settings.time_zone)
