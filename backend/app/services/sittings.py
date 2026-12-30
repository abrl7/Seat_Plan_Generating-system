"""Who sits which paper: the students of its batches, and those resitting it.

Only the batches and the resitting students are stored. The full list is worked
out each time, so it always matches the current students.
"""

from collections import defaultdict
from datetime import date

from sqlalchemy import Select, delete, select, union
from sqlalchemy.orm import Session

from app.errors import BadRequestError, ConflictError, NotFoundError
from app.models import (
    Batch,
    Course,
    Department,
    Exam,
    ExamDay,
    Paper,
    PaperBatch,
    PaperResit,
    Section,
    Student,
)
from app.services import crud


def add_resit(db: Session, paper: Paper, student: Student) -> None:
    """A clash with another paper is allowed here, and shown as a warning.

    It can also appear later, when a date moves or a student changes batch, so
    refusing it here would not be enough.
    """
    exam = db.get(Exam, db.get(ExamDay, paper.exam_day_id).exam_id)
    batch_id, faculty_id = db.execute(
        select(Section.batch_id, Department.faculty_id)
        .join(Batch, Section.batch_id == Batch.id)
        .join(Course, Batch.course_id == Course.id)
        .join(Department, Course.department_id == Department.id)
        .where(Section.id == student.section_id)
    ).one()
    if exam.faculty_id not in (None, faculty_id):
        raise BadRequestError("This exam is only for students of its own faculty.")
    if not student.is_active:
        raise ConflictError("This student has left. Change their status first.")
    if db.get(PaperBatch, (paper.id, batch_id)):
        raise ConflictError("This student already sits this paper with their batch.")
    crud.create_row(db, PaperResit(paper_id=paper.id, student_id=student.id))


def remove_resit(db: Session, paper: Paper, student_id: int) -> None:
    removed = db.execute(
        delete(PaperResit).where(
            PaperResit.paper_id == paper.id, PaperResit.student_id == student_id
        )
    )
    db.commit()
    if removed.rowcount == 0:
        raise NotFoundError("This student is not resitting this paper.")


def read_paper(db: Session, paper: Paper) -> dict:
    day = db.get(ExamDay, paper.exam_day_id)
    exam = db.get(Exam, day.exam_id)

    resits, students = _list_sitting(db, paper)
    return {
        "id": paper.id,
        "exam_day_id": paper.exam_day_id,
        "subject": paper.subject,
        "code": paper.code,
        "exam_id": exam.id,
        "exam_name": exam.name,
        "held_on": day.held_on,
        "resits": resits,
        "students": students,
        "clashes": [
            clash
            for clash in find_clashes(db, [day.held_on])
            if paper.id in clash["paper_ids"]
        ],
    }


def list_in_seat_order(db: Session, paper: Paper) -> list[int]:
    """The ids of everyone who needs a seat. Resitting students come first."""
    resits, students = _list_sitting(db, paper)
    return [student["id"] for student in resits + students if student["is_active"]]


def _list_sitting(db: Session, paper: Paper) -> tuple[list[dict], list[dict]]:
    """The resitting students of a paper, and those of its batches."""
    resit_ids = select(PaperResit.student_id).where(PaperResit.paper_id == paper.id)
    batch_ids = select(PaperBatch.batch_id).where(PaperBatch.paper_id == paper.id)
    # Resitting students who have left stay in this list, so they can be removed.
    resits = _list_students(db, Student.id.in_(resit_ids))
    students = _list_students(
        db,
        Batch.id.in_(batch_ids),
        Student.is_active,
        Student.id.not_in(resit_ids),
    )
    return resits, students


def _list_students(db: Session, *filters) -> list[dict]:
    rows = db.execute(
        select(
            Student.id,
            Student.roll_number,
            Student.full_name,
            Student.is_active,
            Course.code.label("course_code"),
            Batch.intake_year,
            Section.name.label("section_name"),
        )
        .join(Section, Student.section_id == Section.id)
        .join(Batch, Section.batch_id == Batch.id)
        .join(Course, Batch.course_id == Course.id)
        .where(*filters)
        .order_by(Student.roll_number)
    )
    return [dict(row) for row in rows.mappings()]


def find_clashes(db: Session, dates: list[date]) -> list[dict]:
    """Students with more than one paper on one of these dates, in any exam.

    A batch never has two papers on one date, so every clash involves someone who
    resits. That lets us look at those few students instead of at everyone.
    """
    resitting = (
        select(PaperResit.student_id)
        .join(Paper, PaperResit.paper_id == Paper.id)
        .join(ExamDay, Paper.exam_day_id == ExamDay.id)
        .where(ExamDay.held_on.in_(dates))
    )

    def finish(query: Select) -> Select:
        return query.join(ExamDay, Paper.exam_day_id == ExamDay.id).where(
            ExamDay.held_on.in_(dates), Student.id.in_(resitting), Student.is_active
        )

    columns = (
        Student.id.label("student_id"),
        Student.roll_number,
        Student.full_name,
        ExamDay.held_on,
        ExamDay.exam_id,
        Paper.id.label("paper_id"),
        Paper.subject,
    )
    with_batch = finish(
        select(*columns)
        .select_from(Student)
        .join(Section, Student.section_id == Section.id)
        .join(PaperBatch, PaperBatch.batch_id == Section.batch_id)
        .join(Paper, PaperBatch.paper_id == Paper.id)
    )
    as_resit = finish(
        select(*columns)
        .select_from(Student)
        .join(PaperResit, PaperResit.student_id == Student.id)
        .join(Paper, PaperResit.paper_id == Paper.id)
    )
    # UNION also removes a paper that a student has in both ways.
    papers_of = defaultdict(list)
    query = union(with_batch, as_resit).order_by("held_on", "roll_number", "subject")
    for row in db.execute(query):
        papers_of[row.held_on, row.student_id].append(row)

    return [
        {
            "held_on": held_on,
            "student_id": student_id,
            "roll_number": rows[0].roll_number,
            "full_name": rows[0].full_name,
            "subjects": [row.subject for row in rows],
            "paper_ids": {row.paper_id for row in rows},
            "exam_ids": {row.exam_id for row in rows},
        }
        for (held_on, student_id), rows in papers_of.items()
        if len(rows) > 1
    ]
