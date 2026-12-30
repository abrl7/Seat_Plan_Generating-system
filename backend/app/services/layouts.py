"""Reading and saving the benches of a room."""

from sqlalchemy import ScalarSelect, delete, func, select
from sqlalchemy.orm import Session

from app.errors import ConflictError
from app.models import Bench, Room
from app.schemas.venues import LayoutRead, LayoutUpdate
from app.services import crud


def usable_seats() -> ScalarSelect:
    """Counts a room's seats inside a query on rooms. Broken benches don't count."""
    return (
        select(func.coalesce(func.sum(Bench.seats), 0))
        .where(Bench.room_id == Room.id, Bench.is_broken.is_(False))
        .correlate(Room)
        .scalar_subquery()
    )


def label_benches(benches: list[dict]) -> dict[tuple[int, int], str]:
    """The label of each position with a bench: A1, A2, B1.

    Gaps get no number and empty rows get no letter. labelGrid in the frontend's
    layout.js does the same, so change both together.
    """
    labels = {}
    letters = numbers = last_row = 0
    for row, column in sorted((b["row_number"], b["column_number"]) for b in benches):
        if row != last_row:
            letters, numbers, last_row = letters + 1, 0, row
        numbers += 1
        # 1 -> A and 26 -> Z. After that, 27 -> AA. A room has at most 30 rows.
        letter = chr(64 + letters) if letters <= 26 else f"A{chr(64 + letters - 26)}"
        labels[row, column] = f"{letter}{numbers}"
    return labels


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
