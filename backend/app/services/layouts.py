"""Reading and saving the benches of a room."""

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.errors import ConflictError
from app.models import Bench, Room
from app.schemas.venues import LayoutRead, LayoutUpdate
from app.services import crud


def read_layout(db: Session, room: Room) -> LayoutRead:
    benches = db.scalars(
        select(Bench)
        .where(Bench.room_id == room.id)
        .order_by(Bench.row_number, Bench.column_number)
    )
    return LayoutRead(version=room.layout_version, benches=list(benches))


def save_layout(db: Session, room: Room, layout: LayoutUpdate) -> LayoutRead:
    """Replace all benches of a room, unless someone else saved in the meantime.

    Every save raises the room's version. If the admin started from an older
    version, saving would silently wipe out the other person's work, so we
    refuse. This is called optimistic locking.
    """
    # Reads the room again and makes a second save wait until this one is done.
    db.refresh(room, with_for_update=True)
    if room.layout_version != layout.version:
        raise ConflictError("Someone else has changed this layout since you opened it.")

    with crud.saving(db):
        db.execute(delete(Bench).where(Bench.room_id == room.id))
        db.add_all(Bench(room_id=room.id, **b.model_dump()) for b in layout.benches)
        room.layout_version += 1
    return read_layout(db, room)
