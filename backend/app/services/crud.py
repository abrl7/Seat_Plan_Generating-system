"""Create, read, update and delete steps that every table shares."""

from collections.abc import Iterator
from contextlib import contextmanager

from psycopg.errors import UniqueViolation
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import Base
from app.errors import ConflictError, NotFoundError

DUPLICATE_MESSAGES = {
    "uq_faculties_name": "A faculty with this name already exists.",
    "uq_faculties_code": "A faculty with this code already exists.",
    "uq_departments_faculty_id_name": "This faculty already has a department with this name.",
    "uq_departments_faculty_id_code": "This faculty already has a department with this code.",
    "uq_courses_department_id_name": "This department already has a course with this name.",
    "uq_courses_code": "A course with this code already exists.",
    "uq_batches_course_id_intake_year": "This course already has a batch for this year.",
    "uq_sections_batch_id_name": "This batch already has a section with this name.",
    "uq_buildings_faculty_id_name": "This faculty already has a building with this name.",
    "uq_buildings_faculty_id_code": "This faculty already has a building with this code.",
    "uq_rooms_building_id_name": "This building already has a room with this name.",
    "uq_benches_room_id_row_number_column_number": "Two benches are in the same position.",
    # Roll numbers are unique across the university, so the other student can be in
    # a faculty this admin can't see.
    "uq_students_roll_number": "Another student at the university has this roll number.",
    "uq_students_email": "Another student at the university has this email.",
    "uq_exams_faculty_id_name": "An exam with this name already exists.",
    "uq_exam_days_exam_id_held_on": "This exam already has this date.",
    "uq_papers_exam_day_id_subject": (
        "This date already has a paper with this name. Add the batches to that one, "
        "or use another name if the questions differ."
    ),
    "pk_paper_resits": "This student is already resitting this paper.",
    "uq_users_email": "An account with this email already exists.",
}


@contextmanager
def saving(db: Session) -> Iterator[None]:
    """Commit at the end, turning database errors into readable ones.

    We let PostgreSQL find duplicates instead of checking first. Two admins
    saving at the same moment could both pass a check made in Python.
    """
    try:
        yield
        db.commit()
    except IntegrityError as error:
        db.rollback()
        if isinstance(error.orig, UniqueViolation):
            constraint = error.orig.diag.constraint_name
            message = DUPLICATE_MESSAGES.get(constraint, "This already exists.")
            raise ConflictError(message) from error
        raise ConflictError(
            "This was changed by someone else. Reload and try again."
        ) from error


def get_row[Row: Base](db: Session, model: type[Row], row_id: int) -> Row:
    row = db.get(model, row_id)
    if row is None:
        raise NotFoundError(f"{model.__name__} not found.")
    return row


def create_row[Row: Base](db: Session, row: Row) -> Row:
    with saving(db):
        db.add(row)
    return row


def update_row[Row: Base](
    db: Session, model: type[Row], row_id: int, changes: dict
) -> Row:
    row = get_row(db, model, row_id)
    with saving(db):
        for field, value in changes.items():
            setattr(row, field, value)
    return row


def delete_row(db: Session, model: type[Base], row_id: int, *, in_use: str) -> None:
    row = get_row(db, model, row_id)
    try:
        db.delete(row)
        db.commit()
    except IntegrityError as error:
        db.rollback()
        raise ConflictError(in_use) from error
