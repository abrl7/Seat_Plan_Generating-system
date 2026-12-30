"""The public demo: anyone can log in with a button, and the data resets every day.

Only used with DEMO_MODE=true.
"""

import secrets
from datetime import timedelta

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app import clock
from app.config import settings
from app.database import Base, engine
from app.errors import ForbiddenError, NotFoundError
from app.models import (
    Batch,
    Course,
    DemoState,
    ExamDay,
    ExamKind,
    Faculty,
    Role,
    Room,
    SeatPlan,
    User,
)
from app.services import auth, crud, exam_rooms, exams, plan_changes, plans, test_data, users
from app.services.seating import Settings

RESET_AFTER = timedelta(hours=24)
LOCK_ID = 7_310_001  # any number, as long as nothing else in the app uses it


class NotADemoError(Exception):
    pass


def login(db: Session) -> tuple[User, str]:
    """Log in without a password, as the admin of the made-up faculty."""
    if not settings.demo_mode:
        raise NotFoundError("This is not a demo.")
    prepare(db)
    return auth.start_session(db, db.scalar(select(User).order_by(User.id).limit(1)))


def forbid_in_demo() -> None:
    if settings.demo_mode:
        raise ForbiddenError("The demo account can't do this, because everyone shares it.")


def prepare(db: Session) -> bool:
    """Fill the demo with fresh data if it is empty or a day old. True if it did."""
    # Two visitors could arrive at once. The second waits here, and then finds the
    # work done. This lock needs its own connection, because the steps below commit
    # several times, and a normal lock ends with the first commit.
    with engine.connect() as connection:
        connection.execute(text("SELECT pg_advisory_lock(:id)"), {"id": LOCK_ID})
        try:
            state = db.get(DemoState, 1, populate_existing=True)
            if state is None:
                _check_empty(db)
                state = DemoState(id=1)
                db.add(state)
                db.commit()
            if state.reset_at and clock.now() - state.reset_at < RESET_AFTER:
                return False
            _delete_everything(db)
            _create_example(db)
            # Last, so that a reset that stopped halfway starts again next time.
            db.get(DemoState, 1).reset_at = clock.now()
            db.commit()
            return True
        finally:
            connection.execute(text("SELECT pg_advisory_unlock(:id)"), {"id": LOCK_ID})


def _check_empty(db: Session) -> None:
    """Never turn a database with real data into a demo by accident."""
    if db.scalar(select(User.id).limit(1)) or db.scalar(select(Faculty.id).limit(1)):
        raise NotADemoError(
            "DEMO_MODE is on, but this database already has data and is not a demo. "
            "The demo would delete it. Use an empty database, or turn DEMO_MODE off."
        )


def _delete_everything(db: Session) -> None:
    state = db.get(DemoState, 1, populate_existing=True)
    if state is None:
        raise NotADemoError("This database is not a demo.")
    state.reset_at = None
    db.flush()
    tables = ", ".join(
        table.name
        for table in Base.metadata.sorted_tables
        if table.name != DemoState.__tablename__
    )
    # The IDs start at 1 again, so old links to the example still work.
    db.execute(text(f"TRUNCATE {tables} RESTART IDENTITY CASCADE"))
    db.commit()
    db.expire_all()


def _create_example(db: Session) -> None:
    test_data.create_test_data(db)
    faculty_id = db.scalar(select(Faculty.id))
    admin = users.create_user(
        db,
        email="demo@example.com",
        full_name="Demo Admin",
        role=Role.FACULTY_ADMIN,
        faculty_id=faculty_id,
        password=secrets.token_urlsafe(32),  # nobody knows it: only the button works
        must_change_password=False,
    )
    ready = _create_exam_day(
        db, admin, "First Term Examination", 3, 2025,
        {"BCE": "Engineering Mathematics", "BSE": "Programming in C", "BBA": "Business Law"},
    )  # fmt: skip
    exam_rooms.save_rooms(db, ready.id, list(db.scalars(select(Room.id).order_by(Room.name))))
    plans.make_plan(db, ready.id, Settings())
    version = db.scalar(select(SeatPlan.version).where(SeatPlan.exam_day_id == ready.id))
    plan_changes.publish(db, ready.id, version)
    # Tomorrow, and without a seat plan, so visitors have something to do.
    _create_exam_day(
        db, admin, "Internal Assessment", 1, 2024,
        {"BCT": "Digital Logic", "BHM": "Food Science"},
    )  # fmt: skip


def _create_exam_day(
    db: Session, admin: User, name: str, in_days: int, year: int, subjects: dict[str, str]
) -> ExamDay:
    """An exam with one date. Subjects are given for each course code."""
    exam = exams.create_exam(
        db,
        admin,
        {
            "name": name,
            "kind": ExamKind.INTERNAL,
            "faculty_id": admin.faculty_id,
            "start_time": clock.time(10),
        },
    )
    held_on = clock.now().date() + timedelta(days=in_days)
    day = crud.create_row(db, ExamDay(exam_id=exam.id, held_on=held_on))
    for course, subject in subjects.items():
        batch_id = db.scalar(
            select(Batch.id)
            .join(Course, Batch.course_id == Course.id)
            .where(Course.code == f"TEST-{course}", Batch.intake_year == year)
        )
        exams.create_paper(db, day.id, {"subject": subject, "code": None}, [batch_id])
    return day
