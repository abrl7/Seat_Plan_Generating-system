"""Tables for the places where exams happen.

Faculty -> Building -> Room
"""

from sqlalchemy import ForeignKey, String, UniqueConstraint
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
