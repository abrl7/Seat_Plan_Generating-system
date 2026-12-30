"""Sends the emails of each exam date at the right time, and reminds the admins
while its seat plan isn't ready.

    5 pm the day before sending   first reminder
    1 hour before sending         urgent reminder
    the sending time              students get their emails, or admins hear why not

The worker calls run_timers() every few seconds. What was already done is saved in
email_timers, so nothing happens twice, and a worker that starts late catches up.
"""

import logging
from datetime import date, datetime, time, timedelta

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app import clock
from app.config import settings
from app.errors import AppError, BadRequestError
from app.models import (
    Email,
    EmailTimer,
    Exam,
    ExamDay,
    Faculty,
    Paper,
    Role,
    SeatPlan,
    User,
)
from app.services import availability, crud, emails, plans

USUAL_TIME = time(8)
# If 8 am is too close to the exam, or after it.
MIN_BEFORE_EXAM = timedelta(hours=2)
FIRST_REMINDER = time(17)
URGENT_BEFORE = timedelta(hours=1)
MAX_DAYS_BEFORE = 7

logger = logging.getLogger("worker")


# When


def usual_time(held_on: date, start_time: time) -> datetime:
    morning = datetime.combine(held_on, USUAL_TIME, tzinfo=settings.time_zone)
    return min(morning, clock.exam_start(held_on, start_time) - MIN_BEFORE_EXAM)


def sending_time(day: ExamDay, exam: Exam, timer: EmailTimer | None) -> datetime:
    """The time an admin chose, or else the usual one."""
    if timer and timer.chosen_time:
        # The exam may start earlier now than when the time was chosen.
        if timer.chosen_time < clock.exam_start(day.held_on, exam.start_time):
            return timer.chosen_time.astimezone(settings.time_zone)
    return usual_time(day.held_on, exam.start_time)


def choose_time(db: Session, day_id: int, chosen: datetime | None) -> None:
    """Nothing chosen means the usual time. The time is meant as at the university."""
    day = availability.lock_day(db, day_id)
    exam = db.get(Exam, day.exam_id)
    if chosen is not None:
        chosen = chosen.replace(tzinfo=settings.time_zone)
        start = clock.exam_start(day.held_on, exam.start_time)
        if chosen <= clock.now():
            raise BadRequestError("This time has already passed.")
        if chosen >= start:
            raise BadRequestError("Choose a time before the exam starts.")
        if chosen < start - timedelta(days=MAX_DAYS_BEFORE):
            raise BadRequestError(
                f"Choose a time at most {MAX_DAYS_BEFORE} days before the exam."
            )
    with crud.saving(db):
        _get_timer(db, day).chosen_time = chosen


def _stage_at(now: datetime, send_at: datetime) -> str | None:
    first = datetime.combine(
        send_at.date() - timedelta(days=1), FIRST_REMINDER, tzinfo=settings.time_zone
    )
    if now >= send_at:
        return "due"
    if now >= send_at - URGENT_BEFORE:
        return "urgent"
    return "first" if now >= first else None


def _done_stage(timer: EmailTimer | None, send_at: datetime) -> str | None:
    # After a change of the time, everything starts again.
    return timer.done_stage if timer and timer.done_for == send_at else None


def _get_timer(db: Session, day: ExamDay) -> EmailTimer:
    """Only call this with the date locked, so nobody else adds the same row."""
    timer = db.get(EmailTimer, day.id, populate_existing=True)
    if timer is None:
        timer = EmailTimer(exam_day_id=day.id)
        db.add(timer)
    return timer


# The worker's part


def run_timers(db: Session) -> None:
    day_ids = []
    for day, exam, timer in _coming_days(db):
        send_at = sending_time(day, exam, timer)
        stage = _stage_at(clock.now(), send_at)
        if stage and stage != _done_stage(timer, send_at):
            day_ids.append(day.id)
    db.commit()
    for day_id in day_ids:
        try:
            _run_stage(db, day_id)
        except Exception:
            # One broken date must not stop the emails of the others.
            db.rollback()
            logger.exception("The timer of exam date %s failed.", day_id)


def _run_stage(db: Session, day_id: int) -> None:
    # Another worker may be doing this too. After waiting for the lock, look again.
    day = availability.lock_day(db, day_id)
    exam = db.get(Exam, day.exam_id, populate_existing=True)
    timer = _get_timer(db, day)
    send_at = sending_time(day, exam, timer)
    stage = _stage_at(clock.now(), send_at)
    if stage is None or stage == _done_stage(timer, send_at):
        db.commit()
        return

    timer.done_for = send_at
    timer.done_stage = stage
    timer.was_missed = False
    if stage != "due":
        if problem := find_problem(db, day):
            _write_to_admins(db, day, exam, send_at, stage, problem)
        db.commit()
        return
    try:
        # Saves the timer together with the queue: both or neither.
        count = emails.queue_emails(db, day_id)
        logger.info("Timer: queued %s emails for %s.", count, day.held_on)
    except AppError as error:
        # This also gives up the lock, so another worker may have been faster.
        db.rollback()
        day = availability.lock_day(db, day_id)
        timer = _get_timer(db, day)
        if _done_stage(timer, send_at) == stage:
            db.commit()
            return
        timer.done_for = send_at
        timer.done_stage = stage
        timer.was_missed = True
        problem = find_problem(db, day) or str(error)
        _write_to_admins(db, day, exam, send_at, stage, problem)
        db.commit()
        logger.warning("Timer: no emails for %s. %s", day.held_on, problem)


def _coming_days(db: Session) -> list:
    """Dates with papers whose exam hasn't started. Others need no emails."""
    now = clock.now()
    today = now.astimezone(settings.time_zone).date()
    query = (
        select(ExamDay, Exam, EmailTimer)
        .join(Exam, ExamDay.exam_id == Exam.id)
        .outerjoin(EmailTimer, EmailTimer.exam_day_id == ExamDay.id)
        .where(
            # One more day for the reminder on the day before.
            ExamDay.held_on.between(today, today + timedelta(days=MAX_DAYS_BEFORE + 1)),
            select(Paper.id).where(Paper.exam_day_id == ExamDay.id).exists(),
        )
        .order_by(ExamDay.held_on, Exam.start_time, ExamDay.id)
        .execution_options(populate_existing=True)
    )
    return [
        (day, exam, timer)
        for day, exam, timer in db.execute(query)
        if now < clock.exam_start(day.held_on, exam.start_time)
    ]


def find_problem(db: Session, day: ExamDay) -> str | None:
    """Why students can't be told their seats yet."""
    plan = db.scalar(select(SeatPlan).where(SeatPlan.exam_day_id == day.id))
    if plan is None:
        return "There is no seat plan yet."
    if plans.is_outdated(db, day, plan):
        return "The seat plan is out of date."
    if plan.published_at is None:
        return "The seat plan is not published."
    return None


# Telling the admins


def _find_admins(db: Session, exam: Exam) -> list[User]:
    """The faculty's admins for its own exams, and super admins for board exams.

    Super admins also stand in for a faculty that has no active admin.
    """
    active = select(User).where(User.is_active).order_by(User.id)
    if exam.faculty_id is not None:
        if admins := db.scalars(active.where(User.faculty_id == exam.faculty_id)).all():
            return list(admins)
    return list(db.scalars(active.where(User.role == Role.SUPER_ADMIN)))


def _write_to_admins(
    db: Session, day: ExamDay, exam: Exam, send_at: datetime, stage: str, problem: str
) -> None:
    date_text = emails.write_date(day.held_on)
    if stage == "due":
        start = "No emails sent"
        advice = (
            "Students were NOT told their seats. Publish the plan, then press "
            '"Send emails" on the page "Emails to students" of this date.'
        )
    else:
        start = "Urgent" if stage == "urgent" else "Reminder"
        advice = (
            f"Students get their emails on {emails.write_date(send_at.date())} at "
            f"{send_at:%I:%M %p}, but only if the plan is up to date and published "
            "by then."
        )
    faculty = db.get(Faculty, exam.faculty_id).name if exam.faculty_id else "Board exam"
    # Only the newest reminder counts.
    db.execute(
        delete(Email).where(
            Email.exam_day_id == day.id,
            Email.student_id.is_(None),
            Email.status.in_(["waiting", "failed"]),
        )
    )
    for admin in _find_admins(db, exam):
        db.add(
            Email(
                exam_day_id=day.id,
                mode=settings.email_mode,
                address=admin.email,
                subject=" ".join(f"{start}: {exam.name}, {date_text}".split()),
                body=(
                    f"Dear {admin.full_name},\n\n"
                    f"{problem}\n\n"
                    f"Exam:      {exam.name} ({faculty})\n"
                    f"Date:      {date_text}\n"
                    f"Time:      {exam.start_time:%I:%M %p}\n\n"
                    f"{advice}\n\n"
                    "This email was sent automatically.\n"
                ),
                details="",
            )
        )


def list_reminders(db: Session, user: User) -> list[dict]:
    """What this admin should do soon. Worked out each time, so it is never old."""
    is_worker_running = emails.is_worker_running(db)
    reminders = []
    for day, exam, timer in _coming_days(db):
        send_at = sending_time(day, exam, timer)
        stage = _stage_at(clock.now(), send_at)
        if stage is None or user.id not in {a.id for a in _find_admins(db, exam)}:
            continue
        is_done = _done_stage(timer, send_at) == "due"
        problem = find_problem(db, day)
        if problem is None:
            if is_done and timer.was_missed:
                problem = "The emails to students were not sent."
            elif not is_done and not is_worker_running:
                problem = "The program that sends emails is not running."
            else:
                continue
        reminders.append(
            {
                "exam_day_id": day.id,
                "exam_name": exam.name,
                "held_on": day.held_on,
                "send_at": send_at.replace(tzinfo=None),
                "is_late": stage == "due",
                "problem": problem,
            }
        )
    return reminders


def read_time(db: Session, day: ExamDay) -> dict:
    timer = db.get(EmailTimer, day.id)
    exam = db.get(Exam, day.exam_id)
    send_at = sending_time(day, exam, timer)
    usual = usual_time(day.held_on, exam.start_time)
    return {
        # Without a time zone, so that every browser shows the university's time.
        "send_at": send_at.replace(tzinfo=None),
        "usual_time": usual.replace(tzinfo=None),
        "has_timer_run": _done_stage(timer, send_at) == "due",
    }
