"""Course endpoints."""

from fastapi import APIRouter, status

from app.models import Course, Department
from app.routers.common import CurrentUser, DbSession, FilterId, PathId
from app.schemas.academic import CourseCreate, CourseRead, CourseUpdate
from app.services import crud, permissions

router = APIRouter(prefix="/courses", tags=["courses"])


@router.get("")
def list_courses(
    user: CurrentUser, db: DbSession, department_id: FilterId = None
) -> list[CourseRead]:
    return permissions.list_rows(
        db, user, Course, order_by=Course.name, department_id=department_id
    )


@router.get("/{course_id}")
def get_course(course_id: PathId, user: CurrentUser, db: DbSession) -> CourseRead:
    return permissions.get_row(db, user, Course, course_id)


@router.post("", status_code=status.HTTP_201_CREATED)
def create_course(data: CourseCreate, user: CurrentUser, db: DbSession) -> CourseRead:
    permissions.get_row(db, user, Department, data.department_id)
    return crud.create_row(db, Course(**data.model_dump()))


@router.patch("/{course_id}")
def update_course(
    course_id: PathId, data: CourseUpdate, user: CurrentUser, db: DbSession
) -> CourseRead:
    permissions.get_row(db, user, Course, course_id)
    changes = data.model_dump(exclude_unset=True)
    return crud.update_row(db, Course, course_id, changes)


@router.delete("/{course_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_course(course_id: PathId, user: CurrentUser, db: DbSession) -> None:
    permissions.get_row(db, user, Course, course_id)
    crud.delete_row(
        db,
        Course,
        course_id,
        in_use="This course still has batches. Remove them first.",
    )
