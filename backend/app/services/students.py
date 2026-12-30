"""Searching students, one page at a time."""

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.models import Batch, Course, Department, Section, Student, User
from app.services import permissions

PAGE_SIZE = 50


def matching(search: str) -> list:
    """Filters on Student for a search text."""
    # Every word must match, so "ram sharma" also finds "Ram Bahadur Sharma".
    # autoescape: a typed % or _ is searched for, instead of matching anything.
    return [
        or_(
            Student.roll_number.icontains(word, autoescape=True),
            Student.full_name.icontains(word, autoescape=True),
        )
        for word in search.split()
    ]


def list_students(
    db: Session, user: User, *, section_id: int | None, search: str, page: int
) -> dict:
    allowed_ids = permissions.allowed(user, Student).with_only_columns(Student.id)
    filters = [Student.id.in_(allowed_ids)]
    if section_id is not None:
        filters.append(Student.section_id == section_id)
    filters += matching(search)

    total = db.scalar(select(func.count()).select_from(Student).where(*filters))
    # Deleting the only student on the last page would leave an empty page, so
    # go no further than the last one.
    last_page = max(1, -(-total // PAGE_SIZE))  # division, rounded up
    page = min(page, last_page)

    # One query with joins. Looking up the section of each student separately
    # would take 50 extra queries per page.
    rows = db.execute(
        select(
            *Student.__table__.columns,
            Section.name.label("section_name"),
            Section.batch_id,
            Batch.intake_year,
            Batch.course_id,
            Course.code.label("course_code"),
            Course.department_id,
            Department.faculty_id,
        )
        .join(Section, Student.section_id == Section.id)
        .join(Batch, Section.batch_id == Batch.id)
        .join(Course, Batch.course_id == Course.id)
        .join(Department, Course.department_id == Department.id)
        .where(*filters)
        .order_by(Student.roll_number)
        .limit(PAGE_SIZE)
        .offset((page - 1) * PAGE_SIZE)
    )
    return {
        "items": [dict(row) for row in rows.mappings()],
        "total": total,
        "page": page,
        "page_size": PAGE_SIZE,
    }
