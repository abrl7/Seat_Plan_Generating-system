"""Which students need an email about their seat, and what it says.

Nothing is sent here. This file only fills the queue that the worker empties. That
way the website stays fast, and nothing is lost if a program stops halfway.
"""

from collections import defaultdict
from datetime import date, timedelta

from sqlalchemy import delete, insert, select, update
from sqlalchemy.orm import Session

from app import clock
from app.config import settings
from app.errors import ConflictError
from app.models import Email, EmailTimer, ExamDay, SeatPlan, WorkerStatus
from app.services import availability, crud, plan_export

WORKER_TIMEOUT = timedelta(minutes=1)


def queue_emails(db: Session, day_id: int) -> int:
    """Write to everyone who doesn't have a correct email yet. Returns how many.

    Pressing the button twice is harmless: the second time, nobody needs one.
    """
    # Two admins could press it at once. The second waits here until the first is done.
    day = availability.lock_day(db, day_id)
    plan = plan_export.read_published(db, day)
    if plan["is_outdated"]:
        raise ConflictError("This plan is out of date. Update and publish it again first.")
    if _has_started(plan):
        raise ConflictError("This exam has already started.")
    version = _plan_version(db, day)
    earlier = _read_emails(db, day)

    rows = []
    for student in _list_students(plan):
        history = earlier[student["student_id"]]
        if _state(student, history, version) not in ("to_send", "failed"):
            continue
        # After a wrong address was corrected, this is the first email they get.
        was_told = any(
            email.status in ("sent", "sending") and email.address == student["email"]
            for email in history
        )
        rows.append(
            {
                "exam_day_id": day.id,
                "student_id": student["student_id"],
                "plan_version": version,
                "mode": settings.email_mode,
                "address": student["email"],
                "details": student["details"],
                "subject": _write_subject(plan, was_told),
                "body": _write_body(student, was_told),
                "status": "waiting",
                "attempts": 0,
            }
        )
    with crud.saving(db):
        if rows:
            # The new email replaces those that were never delivered.
            db.execute(
                delete(Email).where(
                    Email.exam_day_id == day.id,
                    Email.student_id.in_([row["student_id"] for row in rows]),
                    Email.status.in_(["waiting", "failed"]),
                )
            )
            db.execute(insert(Email), rows)
        # The timer came too early, but now the students are told after all.
        db.execute(
            update(EmailTimer)
            .where(EmailTimer.exam_day_id == day.id)
            .values(was_missed=False)
        )
    return len(rows)


def read_status(db: Session, day: ExamDay) -> dict:
    plan = plan_export.read_published(db, day)
    version = _plan_version(db, day)
    earlier = _read_emails(db, day)
    groups = defaultdict(list)
    for student in _list_students(plan):
        history = earlier[student["student_id"]]
        state = _state(student, history, version)
        groups[state].append(
            {
                "student_id": student["student_id"],
                "roll_number": student["roll_number"],
                "full_name": student["full_name"],
                "room": student["room"],
                "address": student["email"],
                "error": history[-1].error if state == "failed" else None,
            }
        )
    is_running = is_worker_running(db)
    return {
        "exam_id": plan["exam_id"],
        "exam_name": plan["exam_name"],
        "held_on": plan["held_on"],
        "mode": settings.email_mode,
        "test_address": settings.email_test_address,
        "is_worker_running": is_running,
        "worker_problem": _find_problem(db.get(WorkerStatus, 1)) if is_running else None,
        "has_started": _has_started(plan),
        "is_outdated": plan["is_outdated"],
        "to_send": len(groups["to_send"]),
        "waiting": len(groups["waiting"]),
        "sent": len(groups["sent"]),
        "failed": groups["failed"],
        "no_address": groups["no_address"],
    }


def is_worker_running(db: Session) -> bool:
    worker = db.get(WorkerStatus, 1)
    return worker is not None and clock.now() - worker.seen_at < WORKER_TIMEOUT


def _find_problem(worker: WorkerStatus) -> str | None:
    if worker.mode != settings.email_mode:
        return "The worker uses old settings. Restart the worker and the API."
    return worker.problem


def _state(student: dict, history: list[Email], version) -> str:
    """What happened with the email of one student. The history is oldest first."""
    if not student["email"]:
        return "no_address"

    def is_correct(email: Email) -> bool:
        return (email.details, email.address) == (student["details"], student["email"])

    # What counts is the last thing the student was told. "sending" is included,
    # because that email may already be on its way.
    told = [email for email in history if email.status in ("sent", "sending")]
    if told and is_correct(told[-1]):
        return "sent" if told[-1].status == "sent" else "waiting"
    if history and is_correct(history[-1]):
        if history[-1].status == "failed":
            return "failed"
        if history[-1].status == "waiting" and history[-1].plan_version == version:
            return "waiting"
    return "to_send"


def _list_students(plan: dict) -> list[dict]:
    papers = {paper["id"]: paper for paper in plan["papers"]}
    return [
        {
            **seat,
            "room": f"{room['building_code']} {room['name']}",
            "details": _write_details(plan, room, seat, papers[seat["paper_id"]]),
        }
        for room in plan["rooms"]
        for seat in room["seats"]
    ]


def _write_details(plan: dict, room: dict, seat: dict, paper: dict) -> str:
    code = f" ({paper['code']})" if paper["code"] else ""
    floor = "ground floor" if room["floor"] == 0 else f"floor {room['floor']}"
    return "\n".join(
        [
            f"Exam:      {plan['exam_name']}",
            f"Paper:     {paper['subject']}{code}",
            f"Date:      {write_date(plan['held_on'])}",
            f"Time:      {plan['start_time']:%I:%M %p}",
            f"Building:  {room['building_name']}",
            f"Room:      {room['name']}, {floor}",
            f"Bench:     {seat['bench']}",
            f"Seat:      {seat['seat_number']}",
        ]
    )


def write_date(day: date) -> str:
    return f"{day:%A}, {day.day} {day:%B %Y}"


def _write_subject(plan: dict, was_told: bool) -> str:
    start = "Changed exam details" if was_told else "Your exam seat"
    # A line break in a subject could smuggle in extra headers, so none are allowed.
    return " ".join(f"{start}: {plan['exam_name']}, {write_date(plan['held_on'])}".split())


def _write_body(student: dict, was_told: bool) -> str:
    changed = (
        "The details of your exam have changed. Please use these, and not our "
        "earlier email.\n\n"
        if was_told
        else ""
    )
    return (
        f"Dear {student['full_name']},\n\n"
        f"{changed}"
        f"{student['details']}\n\n"
        f"Your roll number: {student['roll_number']}\n\n"
        "How to find your seat: face the front of the room. Row A is at the front. "
        "Benches and seats are counted from the left.\n\n"
        "This email was sent automatically.\n"
    )


def _has_started(plan: dict) -> bool:
    return clock.now() >= clock.exam_start(plan["held_on"], plan["start_time"])


def _plan_version(db: Session, day: ExamDay):
    return db.scalar(select(SeatPlan.version).where(SeatPlan.exam_day_id == day.id))


def _read_emails(db: Session, day: ExamDay) -> dict[int, list[Email]]:
    emails = defaultdict(list)
    for email in db.scalars(
        select(Email)
        # Emails of a trial run don't count once real sending is turned on.
        .where(
            Email.exam_day_id == day.id,
            Email.mode == settings.email_mode,
            Email.student_id.is_not(None),
        )
        .order_by(Email.id)
    ):
        emails[email.student_id].append(email)
    return emails
