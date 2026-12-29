"""Tables for the places where exams happen.

Faculty -> Building -> Room -> Bench
"""

from sqlalchemy import CheckConstraint, ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class Building(Base):
    __tablename__ = "buildings"
    __table_args__ = (
        UniqueConstraint("faculty_id", "name"),
        UniqueConstraint("faculty_id", "code"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    faculty_id: Mapped[int] = mapped_column(
        ForeignKey("faculties.id", ondelete="RESTRICT")
    )
    name: Mapped[str] = mapped_column(String(120))
    code: Mapped[str] = mapped_column(String(20))


class Room(Base):
    __tablename__ = "rooms"
    __table_args__ = (UniqueConstraint("building_id", "name"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    building_id: Mapped[int] = mapped_column(
        ForeignKey("buildings.id", ondelete="RESTRICT")
    )
    # Text, because rooms are called "101" but also "101A" or "Main Hall".
    name: Mapped[str] = mapped_column(String(40))
    # 0 is the ground floor, and basements are below 0.
    floor: Mapped[int]
    # Goes up by one each time the layout is saved. See services/layouts.py.
    layout_version: Mapped[int] = mapped_column(default=0, server_default="0")


class Bench(Base):
    """One bench at one position in a room. A position without a bench is a gap.

    Rows are counted from the front of the room and columns from the left.
    """

    __tablename__ = "benches"
    __table_args__ = (
        UniqueConstraint("room_id", "row_number", "column_number"),
        CheckConstraint("row_number BETWEEN 1 AND 30", name="row_number"),
        CheckConstraint("column_number BETWEEN 1 AND 20", name="column_number"),
        CheckConstraint("seats BETWEEN 1 AND 6", name="seats"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    # CASCADE: benches are part of their room, so they are deleted with it.
    room_id: Mapped[int] = mapped_column(ForeignKey("rooms.id", ondelete="CASCADE"))
    # Not just "row" and "column", because "column" is a reserved word in SQL.
    row_number: Mapped[int]
    column_number: Mapped[int]
    seats: Mapped[int]
    is_broken: Mapped[bool]
