"""Faculty endpoints."""

from fastapi import APIRouter, status

from app.models import Faculty
from app.routers.common import DbSession, PathId
from app.schemas.academic import FacultyCreate, FacultyRead, FacultyUpdate
from app.services import crud

router = APIRouter(prefix="/faculties", tags=["faculties"])


@router.get("")
def list_faculties(db: DbSession) -> list[FacultyRead]:
    return crud.list_rows(db, Faculty, order_by=Faculty.name)


@router.get("/{faculty_id}")
def get_faculty(faculty_id: PathId, db: DbSession) -> FacultyRead:
    return crud.get_row(db, Faculty, faculty_id)


@router.post("", status_code=status.HTTP_201_CREATED)
def create_faculty(data: FacultyCreate, db: DbSession) -> FacultyRead:
    return crud.create_row(db, Faculty(**data.model_dump()))


@router.patch("/{faculty_id}")
def update_faculty(faculty_id: PathId, data: FacultyUpdate, db: DbSession) -> FacultyRead:
    changes = data.model_dump(exclude_unset=True)
    return crud.update_row(db, Faculty, faculty_id, changes)


@router.delete("/{faculty_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_faculty(faculty_id: PathId, db: DbSession) -> None:
    crud.delete_row(
        db, Faculty, faculty_id, in_use="This faculty still has departments. Remove them first."
    )
