"""The rooms used on an exam date."""

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.errors import BadRequestError
from app.models import Building, Exam, ExamDay, ExamDayRoom, Room
from app.services import availability, crud, exams, layouts


def read_day(db: Session, day: ExamDay) -> dict:
    """A date with every room that this exam could use."""
    exam = db.get(Exam, day.exam_id)
    [entry] = exams.read_routine(db, exam, day_id=day.id)

    # Which exam uses each room on this date.
    used = db.execute(
        select(ExamDayRoom.room_id, ExamDay.id, Exam.name)
        .join(ExamDay, ExamDayRoom.exam_day_id == ExamDay.id)
        .join(Exam, ExamDay.exam_id == Exam.id)
        .where(ExamDay.held_on == day.held_on)
    )
    user_of = {room_id: (day_id, name) for room_id, day_id, name in used}

    query = (
        select(
            Room.id,
            Room.name,
            Room.floor,
            Building.name.label("building_name"),
            Building.code.label("building_code"),
            layouts.usable_seats().label("seat_count"),
        )
        .join(Building, Room.building_id == Building.id)
        .order_by(Building.name, Building.id, Room.name)
    )
    rooms = []
    for row in db.execute(_only_allowed(query, exam)).mappings():
        day_id, exam_name = user_of.get(row["id"], (None, None))
        rooms.append(
            {
                **row,
                "is_chosen": day_id == day.id,
                "used_by": exam_name if day_id not in (None, day.id) else None,
            }
        )
    return {**entry, "exam_name": exam.name, "rooms": rooms}


def save_rooms(db: Session, day_id: int, room_ids: list[int]) -> None:
    """Replace the rooms of a date."""
    day = availability.lock_draft_day(db, day_id)
    exam = db.get(Exam, day.exam_id)
    query = select(Room.id).join(Building, Room.building_id == Building.id)
    if not set(db.scalars(_only_allowed(query, exam))).issuperset(room_ids):
        raise BadRequestError("One of these rooms can't be used for this exam.")
    availability.check_rooms(db, room_ids, day.held_on, day.id)
    with crud.saving(db):
        db.execute(delete(ExamDayRoom).where(ExamDayRoom.exam_day_id == day.id))
        db.add_all(
            ExamDayRoom(exam_day_id=day.id, room_id=room_id)
            for room_id in set(room_ids)
        )


def _only_allowed(query, exam: Exam):
    """An internal exam uses its faculty's buildings. A board exam uses any."""
    if exam.faculty_id is None:
        return query
    return query.where(Building.faculty_id == exam.faculty_id)
