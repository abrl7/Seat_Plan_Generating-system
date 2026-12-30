"""Rules for exams, their dates and their papers."""

from collections import defaultdict
from datetime import date

from sqlalchemy import Select, delete, func, select
from sqlalchemy.orm import Session

from app.errors import BadRequestError, ForbiddenError
from app.models import (
    Batch,
    Course,
    Department,
    EmailTimer,
    Exam,
    ExamDay,
    ExamDayRoom,
    ExamKind,
    Faculty,
    Paper,
    PaperBatch,
    PaperResit,
    Role,
    Room,
    SeatPlan,
    Section,
    Student,
    User,
)
from app.services import availability, crud, layouts, permissions, sittings


def create_exam(db: Session, user: User, values: dict) -> Exam:
    faculty_id = values["faculty_id"]
    if values["kind"] == ExamKind.BOARD:
        if user.role != Role.SUPER_ADMIN:
            raise ForbiddenError("Only a super admin can create a board exam.")
        if faculty_id is not None:
            raise BadRequestError("A board exam doesn't belong to a faculty.")
    elif faculty_id is None:
        raise BadRequestError("Choose a faculty for an internal exam.")
    else:
        permissions.get_row(db, user, Faculty, faculty_id)
    return crud.create_row(db, Exam(**values))


def _batch_details() -> Select:
    """Batches with what the exam pages show about them.

    The students are counted each time instead of being stored with the paper, so
    a student who is added later is included automatically.
    """
    student_count = (
        select(func.count())
        .select_from(Student)
        .join(Section, Student.section_id == Section.id)
        .where(Section.batch_id == Batch.id, Student.is_active)
        .scalar_subquery()
    )
    return (
        select(
            Batch.id,
            Course.code.label("course_code"),
            Batch.intake_year,
            student_count.label("student_count"),
        )
        .join(Course, Batch.course_id == Course.id)
        .order_by(Batch.intake_year.desc(), Course.code)
    )


def _allowed_batches(exam: Exam) -> Select:
    """An internal exam is for its own faculty. A board exam is for everyone."""
    query = _batch_details()
    if exam.faculty_id is not None:
        query = query.join(Department, Course.department_id == Department.id).where(
            Department.faculty_id == exam.faculty_id
        )
    return query


def list_batches(db: Session, exam: Exam) -> list[dict]:
    return [dict(row) for row in db.execute(_allowed_batches(exam)).mappings()]


def read_routine(db: Session, exam: Exam, day_id: int | None = None) -> list[dict]:
    """Every date, or only one, with its papers, batches and number of seats.

    The number of queries stays the same, however long the routine is.
    """
    query = select(ExamDay).where(ExamDay.exam_id == exam.id).order_by(ExamDay.held_on)
    if day_id is not None:
        query = query.where(ExamDay.id == day_id)
    days = db.scalars(query).all()
    day_ids = [day.id for day in days]
    papers = db.scalars(
        select(Paper)
        .where(Paper.exam_day_id.in_(day_ids))
        .order_by(Paper.subject)
    ).all()
    batch_rows = db.execute(
        _batch_details()
        .add_columns(PaperBatch.paper_id)
        .join(PaperBatch, PaperBatch.batch_id == Batch.id)
        .where(PaperBatch.paper_id.in_([paper.id for paper in papers]))
    ).mappings()

    # Resitting students who are also in one of the paper's batches are already
    # counted there.
    in_batches = select(PaperBatch.batch_id).where(
        PaperBatch.paper_id == PaperResit.paper_id
    )
    resit_counts = dict(
        db.execute(
            select(PaperResit.paper_id, func.count())
            .join(Student, PaperResit.student_id == Student.id)
            .join(Section, Student.section_id == Section.id)
            .where(
                PaperResit.paper_id.in_([paper.id for paper in papers]),
                Student.is_active,
                Section.batch_id.not_in(in_batches),
            )
            .group_by(PaperResit.paper_id)
        ).all()
    )
    seats_of = defaultdict(list)  # the usable seats of each room in use
    for used_day_id, seats in db.execute(
        select(ExamDayRoom.exam_day_id, layouts.usable_seats())
        .join(Room, ExamDayRoom.room_id == Room.id)
        .where(ExamDayRoom.exam_day_id.in_(day_ids))
    ):
        seats_of[used_day_id].append(seats)

    published_at_of = dict(
        db.execute(
            select(SeatPlan.exam_day_id, SeatPlan.published_at).where(
                SeatPlan.exam_day_id.in_(day_ids)
            )
        ).all()
    )

    def plan_status(day_id: int) -> str | None:
        if day_id not in published_at_of:
            return None
        return "published" if published_at_of[day_id] else "draft"

    clashes_of = defaultdict(list)
    for clash in sittings.find_clashes(db, [day.held_on for day in days]):
        if exam.id in clash["exam_ids"]:
            clashes_of[clash["held_on"]].append(clash)

    batches_of = defaultdict(list)
    for row in batch_rows:
        batches_of[row["paper_id"]].append(dict(row))
    papers_of = defaultdict(list)
    for paper in papers:
        papers_of[paper.exam_day_id].append(
            {
                "id": paper.id,
                "exam_day_id": paper.exam_day_id,
                "subject": paper.subject,
                "code": paper.code,
                "batches": batches_of[paper.id],
                "resit_count": resit_counts.get(paper.id, 0),
            }
        )
    return [
        {
            "id": day.id,
            "exam_id": day.exam_id,
            "held_on": day.held_on,
            "papers": papers_of[day.id],
            "clashes": clashes_of[day.held_on],
            "room_count": len(seats_of[day.id]),
            "seat_count": sum(seats_of[day.id]),
            "plan_status": plan_status(day.id),
        }
        for day in days
    ]


def move_day(db: Session, day_id: int, held_on: date) -> ExamDay:
    day = availability.lock_draft_day(db, day_id)
    batch_ids = list(
        db.scalars(
            select(PaperBatch.batch_id)
            .join(Paper, PaperBatch.paper_id == Paper.id)
            .where(Paper.exam_day_id == day.id)
        )
    )
    availability.check_batches(db, batch_ids, held_on, Paper.exam_day_id != day.id)
    room_ids = list(
        db.scalars(
            select(ExamDayRoom.room_id).where(ExamDayRoom.exam_day_id == day.id)
        )
    )
    availability.check_rooms(db, room_ids, held_on, day.id)
    with crud.saving(db):
        day.held_on = held_on
        # The time an admin chose for the emails belonged to the old date.
        db.execute(delete(EmailTimer).where(EmailTimer.exam_day_id == day.id))
    return day


def delete_day(db: Session, day_id: int) -> None:
    availability.lock_draft_day(db, day_id)
    crud.delete_row(db, ExamDay, day_id, in_use="This date is still in use.")


def create_paper(db: Session, day_id: int, values: dict, batch_ids: list[int]) -> Paper:
    day = availability.lock_draft_day(db, day_id)
    _check_allowed(db, day, batch_ids)
    availability.check_batches(db, batch_ids, day.held_on)
    paper = Paper(exam_day_id=day.id, **values)
    with crud.saving(db):
        db.add(paper)
        db.flush()  # sends the INSERT now, which gives paper its id
        _add_batches(db, paper, batch_ids)
    return paper


def update_paper(
    db: Session, paper: Paper, values: dict, batch_ids: list[int] | None
) -> Paper:
    """Without batch_ids, the batches stay the same."""
    if batch_ids is not None:
        day = availability.lock_draft_day(db, paper.exam_day_id)
        _check_allowed(db, day, batch_ids)
        availability.check_batches(db, batch_ids, day.held_on, Paper.id != paper.id)
    with crud.saving(db):
        for field, value in values.items():
            setattr(paper, field, value)
        if batch_ids is not None:
            db.execute(delete(PaperBatch).where(PaperBatch.paper_id == paper.id))
            _add_batches(db, paper, batch_ids)
    return paper


def delete_paper(db: Session, paper: Paper) -> None:
    availability.lock_draft_day(db, paper.exam_day_id)
    crud.delete_row(db, Paper, paper.id, in_use="This paper is still in use.")


def _add_batches(db: Session, paper: Paper, batch_ids: list[int]) -> None:
    db.add_all(
        PaperBatch(paper_id=paper.id, batch_id=batch_id) for batch_id in set(batch_ids)
    )


def _check_allowed(db: Session, day: ExamDay, batch_ids: list[int]) -> None:
    exam = db.get(Exam, day.exam_id)
    allowed = {batch["id"] for batch in list_batches(db, exam)}
    if not allowed.issuperset(batch_ids):
        raise BadRequestError("One of these batches can't sit this exam.")
