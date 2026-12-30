"""Rules for exams, their dates and their papers."""

from collections import defaultdict
from datetime import date

from sqlalchemy import Select, delete, func, select
from sqlalchemy.orm import Session

from app.errors import (
    BadRequestError,
    ConflictError,
    ForbiddenError,
    NotFoundError,
)
from app.models import (
    Batch,
    Course,
    Department,
    Exam,
    ExamDay,
    ExamKind,
    Faculty,
    Paper,
    PaperBatch,
    PaperResit,
    Role,
    Section,
    Student,
    User,
)
from app.services import crud, permissions, sittings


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


def read_routine(db: Session, exam: Exam) -> list[dict]:
    """Every date with its papers and batches.

    The number of queries stays the same, however long the routine is.
    """
    days = db.scalars(
        select(ExamDay).where(ExamDay.exam_id == exam.id).order_by(ExamDay.held_on)
    ).all()
    papers = db.scalars(
        select(Paper)
        .join(ExamDay, Paper.exam_day_id == ExamDay.id)
        .where(ExamDay.exam_id == exam.id)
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
        }
        for day in days
    ]


def move_day(db: Session, day_id: int, held_on: date) -> ExamDay:
    day = _lock_day(db, day_id)
    batch_ids = list(
        db.scalars(
            select(PaperBatch.batch_id)
            .join(Paper, PaperBatch.paper_id == Paper.id)
            .where(Paper.exam_day_id == day.id)
        )
    )
    _check_free(db, batch_ids, held_on, Paper.exam_day_id != day.id)
    with crud.saving(db):
        day.held_on = held_on
    return day


def create_paper(db: Session, day_id: int, values: dict, batch_ids: list[int]) -> Paper:
    day = _lock_day(db, day_id)
    _check_allowed(db, day, batch_ids)
    _check_free(db, batch_ids, day.held_on)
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
        day = _lock_day(db, paper.exam_day_id)
        _check_allowed(db, day, batch_ids)
        _check_free(db, batch_ids, day.held_on, Paper.id != paper.id)
    with crud.saving(db):
        for field, value in values.items():
            setattr(paper, field, value)
        if batch_ids is not None:
            db.execute(delete(PaperBatch).where(PaperBatch.paper_id == paper.id))
            _add_batches(db, paper, batch_ids)
    return paper


def _add_batches(db: Session, paper: Paper, batch_ids: list[int]) -> None:
    db.add_all(
        PaperBatch(paper_id=paper.id, batch_id=batch_id) for batch_id in set(batch_ids)
    )


def _lock_day(db: Session, day_id: int) -> ExamDay:
    """Make others wait, so the date can't move while we add papers to it."""
    day = db.scalar(
        select(ExamDay)
        .where(ExamDay.id == day_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if day is None:
        raise NotFoundError("ExamDay not found.")
    return day


def _check_allowed(db: Session, day: ExamDay, batch_ids: list[int]) -> None:
    exam = db.get(Exam, day.exam_id)
    allowed = {batch["id"] for batch in list_batches(db, exam)}
    if not allowed.issuperset(batch_ids):
        raise BadRequestError("One of these batches can't sit this exam.")


def _check_free(db: Session, batch_ids: list[int], held_on: date, *others) -> None:
    """Refuse a second paper on the same date, even one in another exam."""
    # Lock the batches until we finish. Otherwise two admins could each add a
    # paper for the same batch at the same moment. The fixed order prevents two
    # requests from waiting for each other forever.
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
