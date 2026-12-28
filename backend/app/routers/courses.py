"""Course endpoints."""

from fastapi import APIRouter, status

from app.models import Course, Department
from app.routers.common import DbSession, FilterId, PathId
from app.schemas.academic import CourseCreate, CourseRead, CourseUpdate
from app.services import crud

router = APIRouter(prefix="/courses", tags=["courses"])


@router.get("")
def list_courses(db: DbSession, department_id: FilterId = None) -> list[CourseRead]:
    return crud.list_rows(db, Course, order_by=Course.name, department_id=department_id)


@router.get("/{course_id}")
def get_course(course_id: PathId, db: DbSession) -> CourseRead:
    return crud.get_row(db, Course, course_id)


@router.post("", status_code=status.HTTP_201_CREATED)
def create_course(data: CourseCreate, db: DbSession) -> CourseRead:
    crud.get_row(db, Department, data.department_id)
    return crud.create_row(db, Course(**data.model_dump()))


@router.patch("/{course_id}")
def update_course(course_id: PathId, data: CourseUpdate, db: DbSession) -> CourseRead:
    changes = data.model_dump(exclude_unset=True)
    return crud.update_row(db, Course, course_id, changes)


@router.delete("/{course_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_course(course_id: PathId, db: DbSession) -> None:
    crud.delete_row(
        db, Course, course_id, in_use="This course still has batches. Remove them first."
    )
