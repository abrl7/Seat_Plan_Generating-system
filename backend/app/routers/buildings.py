"""Building endpoints."""

from fastapi import APIRouter, status

from app.models import Building, Faculty
from app.routers.common import CurrentUser, DbSession, FilterId, PathId
from app.schemas.venues import BuildingCreate, BuildingRead, BuildingUpdate
from app.services import crud, permissions

router = APIRouter(prefix="/buildings", tags=["buildings"])


@router.get("")
def list_buildings(
    user: CurrentUser, db: DbSession, faculty_id: FilterId = None
) -> list[BuildingRead]:
    return permissions.list_rows(
        db, user, Building, order_by=Building.name, faculty_id=faculty_id
    )


@router.get("/{building_id}")
def get_building(
    building_id: PathId, user: CurrentUser, db: DbSession
) -> BuildingRead:
    return permissions.get_row(db, user, Building, building_id)


@router.post("", status_code=status.HTTP_201_CREATED)
def create_building(
    data: BuildingCreate, user: CurrentUser, db: DbSession
) -> BuildingRead:
    permissions.get_row(db, user, Faculty, data.faculty_id)
    return crud.create_row(db, Building(**data.model_dump()))


@router.patch("/{building_id}")
def update_building(
    building_id: PathId, data: BuildingUpdate, user: CurrentUser, db: DbSession
) -> BuildingRead:
    permissions.get_row(db, user, Building, building_id)
    changes = data.model_dump(exclude_unset=True)
    return crud.update_row(db, Building, building_id, changes)


@router.delete("/{building_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_building(building_id: PathId, user: CurrentUser, db: DbSession) -> None:
    permissions.get_row(db, user, Building, building_id)
    crud.delete_row(
        db,
        Building,
        building_id,
        in_use="This building still has rooms. Remove them first.",
    )
