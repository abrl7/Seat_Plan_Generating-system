"""Faculty endpoints."""

from fastapi import APIRouter, Depends, status

from app.models import Faculty
from app.routers.common import CurrentUser, DbSession, PathId, get_super_admin
from app.schemas.academic import FacultyCreate, FacultyRead, FacultyUpdate
from app.services import crud, permissions

router = APIRouter(prefix="/faculties", tags=["faculties"])


@router.get("")
def list_faculties(user: CurrentUser, db: DbSession) -> list[FacultyRead]:
    return permissions.list_rows(db, user, Faculty, order_by=Faculty.name)


@router.get("/{faculty_id}")
def get_faculty(faculty_id: PathId, user: CurrentUser, db: DbSession) -> FacultyRead:
    return permissions.get_row(db, user, Faculty, faculty_id)


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(get_super_admin)],
)
def create_faculty(data: FacultyCreate, db: DbSession) -> FacultyRead:
    return crud.create_row(db, Faculty(**data.model_dump()))


@router.patch("/{faculty_id}", dependencies=[Depends(get_super_admin)])
def update_faculty(
    faculty_id: PathId, data: FacultyUpdate, db: DbSession
) -> FacultyRead:
    changes = data.model_dump(exclude_unset=True)
    return crud.update_row(db, Faculty, faculty_id, changes)


@router.delete(
    "/{faculty_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(get_super_admin)],
)
def delete_faculty(faculty_id: PathId, db: DbSession) -> None:
    crud.delete_row(
        db,
        Faculty,
        faculty_id,
        in_use="This faculty still has departments, buildings, exams or admin accounts. "
        "Remove or move them first.",
    )
