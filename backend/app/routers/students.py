"""Student endpoints."""

from typing import Annotated

from fastapi import APIRouter, Query, status

from app.models import Section, Student
from app.routers.common import CurrentUser, DbSession, FilterId, PathId
from app.schemas.students import (
    StudentCreate,
    StudentPage,
    StudentRead,
    StudentUpdate,
)
from app.services import crud, permissions, students

router = APIRouter(prefix="/students", tags=["students"])


@router.get("")
def list_students(
    user: CurrentUser,
    db: DbSession,
    section_id: FilterId = None,
    search: Annotated[str, Query(max_length=100)] = "",
    page: Annotated[int, Query(ge=1, le=1_000_000)] = 1,
) -> StudentPage:
    return students.list_students(
        db, user, section_id=section_id, search=search, page=page
    )


@router.get("/{student_id}")
def get_student(student_id: PathId, user: CurrentUser, db: DbSession) -> StudentRead:
    return permissions.get_row(db, user, Student, student_id)


@router.post("", status_code=status.HTTP_201_CREATED)
def create_student(
    data: StudentCreate, user: CurrentUser, db: DbSession
) -> StudentRead:
    permissions.get_row(db, user, Section, data.section_id)
    return crud.create_row(db, Student(**data.model_dump()))


@router.patch("/{student_id}")
def update_student(
    student_id: PathId, data: StudentUpdate, user: CurrentUser, db: DbSession
) -> StudentRead:
    permissions.get_row(db, user, Student, student_id)
    changes = data.model_dump(exclude_unset=True)
    if "section_id" in changes:
        # Without this check, an admin could move a student to another faculty.
        permissions.get_row(db, user, Section, changes["section_id"])
    return crud.update_row(db, Student, student_id, changes)


@router.delete("/{student_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_student(student_id: PathId, user: CurrentUser, db: DbSession) -> None:
    permissions.get_row(db, user, Student, student_id)
    crud.delete_row(
        db,
        Student,
        student_id,
        in_use=(
            "This student is resitting a paper or has a seat in a plan. "
            "Mark them as left instead."
        ),
    )
