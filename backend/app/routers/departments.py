"""Department endpoints."""

from fastapi import APIRouter, status

from app.models import Department, Faculty
from app.routers.common import CurrentUser, DbSession, FilterId, PathId
from app.schemas.academic import DepartmentCreate, DepartmentRead, DepartmentUpdate
from app.services import crud, permissions

router = APIRouter(prefix="/departments", tags=["departments"])


@router.get("")
def list_departments(
    user: CurrentUser, db: DbSession, faculty_id: FilterId = None
) -> list[DepartmentRead]:
    return permissions.list_rows(
        db, user, Department, order_by=Department.name, faculty_id=faculty_id
    )


@router.get("/{department_id}")
def get_department(
    department_id: PathId, user: CurrentUser, db: DbSession
) -> DepartmentRead:
    return permissions.get_row(db, user, Department, department_id)


@router.post("", status_code=status.HTTP_201_CREATED)
def create_department(
    data: DepartmentCreate, user: CurrentUser, db: DbSession
) -> DepartmentRead:
    permissions.get_row(db, user, Faculty, data.faculty_id)
    return crud.create_row(db, Department(**data.model_dump()))


@router.patch("/{department_id}")
def update_department(
    department_id: PathId, data: DepartmentUpdate, user: CurrentUser, db: DbSession
) -> DepartmentRead:
    permissions.get_row(db, user, Department, department_id)
    changes = data.model_dump(exclude_unset=True)
    return crud.update_row(db, Department, department_id, changes)


@router.delete("/{department_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_department(department_id: PathId, user: CurrentUser, db: DbSession) -> None:
    permissions.get_row(db, user, Department, department_id)
    crud.delete_row(
        db,
        Department,
        department_id,
        in_use="This department still has courses. Remove them first.",
    )
