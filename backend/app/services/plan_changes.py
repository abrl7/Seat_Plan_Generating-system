"""Changing a seat plan after it was made: moving students, seating late ones,
and publishing.

A plan has two states. A draft can be changed. A published plan is locked, and so
are the papers and rooms of its date, because students rely on what it says.

    draft --publish--> published --unpublish--> draft

Every function locks the exam date first, so two admins can't change it at once.
"""

from uuid import UUID, uuid4

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.errors import BadRequestError, ConflictError, NotFoundError
from app.models import ExamDay, PlanRoom, Room, SeatAssignment, SeatPlan, Student
from app.schemas.plans import SeatChoice
from app.services import availability, crud, plans, seating


def move_student(db: Session, day_id: int, student_id: int, seat: SeatChoice) -> dict:
    """Move a student. If someone already sits there, the two swap seats.

    Returns the moved students who now sit next to someone with the same paper.
    """
    day = availability.lock_draft_day(db, day_id)
    plan = _get_plan(db, day, seat.version)
    student = db.get(SeatAssignment, (plan.id, student_id))
    if student is None:
        raise NotFoundError("This student is not in the seat plan.")
    _check_seat(db, plan, seat)

    position = seat.model_dump(exclude={"version"})
    old_position = {name: getattr(student, name) for name in position}
    other = db.scalar(
        select(SeatAssignment)
        .filter_by(plan_id=plan.id, **position)
        .where(SeatAssignment.student_id != student_id)
    )
    moved_ids = {student_id}
    with crud.saving(db):
        if other:
            # Nobody may share a seat, not even for a moment during a swap. So the
            # other student leaves theirs before the first one takes it.
            moved_ids.add(other.student_id)
            swapped = SeatAssignment(
                plan_id=plan.id,
                student_id=other.student_id,
                paper_id=other.paper_id,
                is_moved=True,
                **old_position,
            )
            db.delete(other)
            db.flush()
            db.expunge(other)
        for name, value in position.items():
            setattr(student, name, value)
        student.is_moved = True
        db.flush()
        if other:
            db.add(swapped)
        plan.version = uuid4()

    problems = seating.find_problems(
        plans.read_placements(db, plan), plans.settings_of(plan)
    )
    in_problems = {side.student_id for problem in problems for side in problem[:2]}
    return {
        "same_paper": list(
            db.scalars(
                select(Student.roll_number)
                .where(Student.id.in_(moved_ids & in_problems))
                .order_by(Student.roll_number)
            )
        )
    }


def update_students(db: Session, day_id: int, version: UUID) -> None:
    """Seat new students and remove those who left. Nobody else moves."""
    day = availability.lock_draft_day(db, day_id)
    plan = _get_plan(db, day, version)
    plans.check_clashes(db, day)
    data = plans.collect(db, day)
    if data.fingerprint() == plan.fingerprint:
        raise ConflictError("This plan is already up to date.")

    settings = plans.settings_of(plan)
    # A student who now has another paper also gets a new seat.
    paper_of = data.paper_of_student()
    placements = [
        placement
        for placement in plans.read_placements(db, plan)
        if paper_of.get(placement.student_id) == placement.paper_id
    ]
    staying = {placement.student_id for placement in placements}
    new_students = [student for student in paper_of if student not in staying]

    old_rooms = {
        room.room_id: room.benches
        for room in db.scalars(select(PlanRoom).where(PlanRoom.plan_id == plan.id))
    }
    changed = {
        room_id
        for room_id in old_rooms.keys() | data.benches.keys()
        if old_rooms.get(room_id) != data.benches.get(room_id)
    }
    in_use = changed & {placement.room_id for placement in placements}
    if in_use:
        name = db.scalar(select(func.min(Room.name)).where(Room.id.in_(in_use)))
        raise ConflictError(
            f"Room {name} has students, but its benches changed or it was removed "
            "from this date. Make a new plan instead."
        )

    added = seating.add_students(
        data.rooms, [(id, paper_of[id]) for id in new_students], placements, settings
    )
    missing = len(new_students) - len(added)
    if missing:
        seats = "1 more seat is" if missing == 1 else f"{missing} more seats are"
        raise BadRequestError(f"{seats} needed. Choose another room for this date.")

    with crud.saving(db):
        in_plan = SeatAssignment.plan_id == plan.id
        db.execute(
            delete(SeatAssignment).where(
                in_plan, SeatAssignment.student_id.not_in(staying)
            )
        )
        db.execute(
            delete(PlanRoom).where(
                PlanRoom.plan_id == plan.id, PlanRoom.room_id.in_(changed)
            )
        )
        plans.insert_rooms(db, plan, data, changed & data.benches.keys())
        plans.insert_placements(db, plan, added)
        plan.fingerprint = data.fingerprint()
        plan.version = uuid4()


def publish(db: Session, day_id: int, version: UUID) -> None:
    """Lock the plan. Neighbours with the same paper are allowed: that is the
    admin's decision, and sometimes there are no better rooms."""
    day = availability.lock_draft_day(db, day_id)
    plan = _get_plan(db, day, version)
    # The date may have moved since, to one where a student has another exam.
    plans.check_clashes(db, day)
    if plans.is_outdated(db, day, plan):
        raise ConflictError("This plan is out of date. Update it before publishing.")
    with crud.saving(db):
        plan.published_at = func.now()
        plan.version = uuid4()


def unpublish(db: Session, day_id: int) -> None:
    day = availability.lock_day(db, day_id)
    plan = _get_plan(db, day)
    if plan.published_at is None:
        raise ConflictError("This plan is not published.")
    with crud.saving(db):
        plan.published_at = None
        plan.version = uuid4()


def _get_plan(db: Session, day: ExamDay, version: UUID | None = None) -> SeatPlan:
    """With a version, refuse if the plan isn't the one the admin is looking at."""
    plan = db.scalar(select(SeatPlan).where(SeatPlan.exam_day_id == day.id))
    if plan is None:
        raise NotFoundError("This date has no seat plan.")
    if version is not None and plan.version != version:
        raise ConflictError(
            "This plan has changed since you opened it. Reload the page and try again."
        )
    return plan


def _check_seat(db: Session, plan: SeatPlan, seat: SeatChoice) -> None:
    room = db.get(PlanRoom, (plan.id, seat.room_id))
    for bench in room.benches if room else []:
        if (bench["row_number"], bench["column_number"]) == (
            seat.row_number,
            seat.column_number,
        ):
            if not bench["is_broken"] and seat.seat_number <= bench["seats"]:
                return
    raise BadRequestError("This seat doesn't exist or its bench is broken.")
