"""Room endpoints."""

from fastapi import APIRouter, status

from app.models import Building, Room
from app.routers.common import CurrentUser, DbSession, FilterId, PathId
from app.schemas.venues import (
    LayoutRead,
    LayoutUpdate,
    RoomCreate,
    RoomRead,
    RoomUpdate,
)
from app.services import crud, layouts, permissions

router = APIRouter(prefix="/rooms", tags=["rooms"])


@router.get("")
def list_rooms(
    user: CurrentUser, db: DbSession, building_id: FilterId = None
) -> list[RoomRead]:
    return permissions.list_rows(
        db, user, Room, order_by=Room.name, building_id=building_id
    )


@router.get("/{room_id}")
def get_room(room_id: PathId, user: CurrentUser, db: DbSession) -> RoomRead:
    return permissions.get_row(db, user, Room, room_id)


@router.post("", status_code=status.HTTP_201_CREATED)
def create_room(data: RoomCreate, user: CurrentUser, db: DbSession) -> RoomRead:
    permissions.get_row(db, user, Building, data.building_id)
    return crud.create_row(db, Room(**data.model_dump()))


@router.patch("/{room_id}")
def update_room(
    room_id: PathId, data: RoomUpdate, user: CurrentUser, db: DbSession
) -> RoomRead:
    permissions.get_row(db, user, Room, room_id)
    changes = data.model_dump(exclude_unset=True)
    return crud.update_row(db, Room, room_id, changes)


@router.delete("/{room_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_room(room_id: PathId, user: CurrentUser, db: DbSession) -> None:
    permissions.get_row(db, user, Room, room_id)
    crud.delete_row(
        db,
        Room,
        room_id,
        in_use=(
            "An exam date or its seat plan uses this room. Remove it from the date, "
            "then make the plan again."
        ),
    )


@router.get("/{room_id}/layout")
def get_layout(room_id: PathId, user: CurrentUser, db: DbSession) -> LayoutRead:
    room = permissions.get_row(db, user, Room, room_id)
    return layouts.read_layout(db, room)


@router.put("/{room_id}/layout")
def save_layout(
    room_id: PathId, data: LayoutUpdate, user: CurrentUser, db: DbSession
) -> LayoutRead:
    room = permissions.get_row(db, user, Room, room_id)
    return layouts.save_layout(db, room, data)
