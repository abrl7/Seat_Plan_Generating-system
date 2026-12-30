"""Making sure nothing is used twice on one date.

There is one shift per day, so on one date a batch has at most one paper, and a
room belongs to at most one exam. Both checks look at every exam.

Each check locks what it looks at until the change is saved. Otherwise two admins
could both find a room free at the same moment, and both take it.
"""

from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.errors import ConflictError, NotFoundError
from app.models import (
    Batch,
    Building,
    Course,
    Exam,
    ExamDay,
    ExamDayRoom,
    Paper,
    PaperBatch,
    Room,
    SeatPlan,
)


def lock_day(db: Session, day_id: int) -> ExamDay:
    """Make others wait, so the date can't move while we add something to it."""
    day = db.scalar(
        select(ExamDay)
        .where(ExamDay.id == day_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if day is None:
        raise NotFoundError("Exam date not found.")
    return day


def lock_draft_day(db: Session, day_id: int) -> ExamDay:
    """Like lock_day, but refuse if the seat plan of this date is published.

    Everything that could change published seats must start with this.
    """
    day = lock_day(db, day_id)
    if db.scalar(
        select(SeatPlan.id).where(
            SeatPlan.exam_day_id == day_id, SeatPlan.published_at.is_not(None)
        )
    ):
        raise ConflictError("The seat plan of this date is published. Unpublish it first.")
    return day


def check_batches(db: Session, batch_ids: list[int], held_on: date, *others) -> None:
    """Refuse a second paper on this date. "others" leaves out what we're editing."""
    # The fixed order prevents two requests from waiting for each other forever.
    db.execute(
        select(Batch.id)
        .where(Batch.id.in_(batch_ids))
        .order_by(Batch.id)
        .with_for_update()
    )
    taken = db.execute(
        select(Course.code, Batch.intake_year, Paper.subject)
        .select_from(PaperBatch)
        .join(Paper, PaperBatch.paper_id == Paper.id)
        .join(ExamDay, Paper.exam_day_id == ExamDay.id)
        .join(Batch, PaperBatch.batch_id == Batch.id)
        .join(Course, Batch.course_id == Course.id)
        .where(PaperBatch.batch_id.in_(batch_ids), ExamDay.held_on == held_on, *others)
        .order_by(Course.code)
        .limit(1)
    ).first()
    if taken:
        code, year, subject = taken
        raise ConflictError(
            f"{code} {year} intake already has a paper on this date: {subject}."
        )


def check_rooms(db: Session, room_ids: list[int], held_on: date, day_id: int) -> None:
    """Refuse rooms that another exam uses on this date."""
    db.execute(
        select(Room.id).where(Room.id.in_(room_ids)).order_by(Room.id).with_for_update()
    )
    taken = db.execute(
        select(Building.code, Room.name, Exam.name)
        .select_from(ExamDayRoom)
        .join(ExamDay, ExamDayRoom.exam_day_id == ExamDay.id)
        .join(Exam, ExamDay.exam_id == Exam.id)
        .join(Room, ExamDayRoom.room_id == Room.id)
        .join(Building, Room.building_id == Building.id)
        .where(
            ExamDayRoom.room_id.in_(room_ids),
            ExamDay.held_on == held_on,
            ExamDay.id != day_id,
        )
        .order_by(Room.name)
        .limit(1)
    ).first()
    if taken:
        building, room, exam = taken
        raise ConflictError(f"{building} {room} is used by {exam} on this date.")
