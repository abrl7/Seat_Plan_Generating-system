"""Which rows an admin may see and change.

Super admins reach everything. Faculty admins reach only what belongs to their
own faculty. For anything else they get "not found", which doesn't reveal
whether it exists.
"""

from sqlalchemy import Select, select
from sqlalchemy.orm import Session

from app.database import Base
from app.errors import NotFoundError
from app.models import (
    Batch,
    Building,
    Course,
    Department,
    Exam,
    ExamDay,
    Faculty,
    Paper,
    Role,
    Room,
    Section,
    Student,
    User,
)

# Each table's link to its parent, used to find the faculty a row belongs to.
PARENTS = {
    Department: (Faculty, Department.faculty_id),
    Course: (Department, Course.department_id),
    Batch: (Course, Batch.course_id),
    Section: (Batch, Section.batch_id),
    Student: (Section, Student.section_id),
    Building: (Faculty, Building.faculty_id),
    Room: (Building, Room.building_id),
    # Board exams have no faculty, so faculty admins never reach them.
    Exam: (Faculty, Exam.faculty_id),
    ExamDay: (Exam, ExamDay.exam_id),
    Paper: (ExamDay, Paper.exam_day_id),
}


def allowed[Row: Base](user: User, model: type[Row]) -> Select[tuple[Row]]:
    """A query for every row of this table that the user may reach."""
    query = select(model)
    if user.role == Role.SUPER_ADMIN:
        return query

    table = model
    while table is not Faculty:
        parent, link = PARENTS[table]
        query = query.join(parent, link == parent.id)
        table = parent
    return query.where(Faculty.id == user.faculty_id)


def list_rows[Row: Base](
    db: Session, user: User, model: type[Row], *, order_by, **filters: int | None
) -> list[Row]:
    """Filters that are None are ignored, so callers can pass optional ones."""
    query = allowed(user, model).order_by(order_by)
    for name, value in filters.items():
        if value is not None:
            query = query.where(getattr(model, name) == value)
    return list(db.scalars(query))


def get_row[Row: Base](db: Session, user: User, model: type[Row], row_id: int) -> Row:
    row = db.scalar(allowed(user, model).where(model.id == row_id))
    if row is None:
        name = "Exam date" if model is ExamDay else model.__name__
        raise NotFoundError(f"{name} not found.")
    return row
