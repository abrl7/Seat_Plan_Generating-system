"""Tables for seat plans.

ExamDay -> SeatPlan -> PlanRoom -> SeatAssignment

A plan keeps its own copy of the benches. The real room can change later, and the
plan must still show the room as it was when the seats were given out.
"""

from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    String,
    UniqueConstraint,
    false,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


def _rule_check(column: str) -> CheckConstraint:
    return CheckConstraint(f"{column} IN ('never', 'avoid', 'allow')", name=column)


class SeatPlan(Base):
    """The settings a plan was made with. What they mean is in services/seating.py."""

    __tablename__ = "seat_plans"
    __table_args__ = (
        CheckConstraint(
            "fill_order IN ('column', 'row', 'zigzag', 'block')", name="fill_order"
        ),
        _rule_check("side_rule"),
        _rule_check("front_rule"),
        _rule_check("diagonal_rule"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    exam_day_id: Mapped[int] = mapped_column(
        ForeignKey("exam_days.id", ondelete="CASCADE"), unique=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    # Empty for a draft. A published plan is locked. See services/plan_changes.py.
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Gets a new random value with every change. Admins send back the one they saw,
    # so nobody changes a plan that is different from what is on their screen.
    version: Mapped[UUID] = mapped_column(
        default=uuid4, server_default=func.gen_random_uuid()
    )
    # A short text calculated from the students, papers and benches. If it differs
    # from today's, something has changed since the plan was made.
    fingerprint: Mapped[str] = mapped_column(String(64))
    fill_order: Mapped[str] = mapped_column(String(10))
    side_rule: Mapped[str] = mapped_column(String(10))
    front_rule: Mapped[str] = mapped_column(String(10))
    diagonal_rule: Mapped[str] = mapped_column(String(10))
    leave_gap: Mapped[bool]
    use_all_rooms: Mapped[bool]


class PlanRoom(Base):
    __tablename__ = "plan_rooms"

    plan_id: Mapped[int] = mapped_column(
        ForeignKey("seat_plans.id", ondelete="CASCADE"), primary_key=True
    )
    room_id: Mapped[int] = mapped_column(
        ForeignKey("rooms.id", ondelete="RESTRICT"), primary_key=True, index=True
    )
    # JSON, because the copy is always written and read as a whole.
    benches: Mapped[list[dict]] = mapped_column(JSONB)


class SeatAssignment(Base):
    """One student in one seat. The database refuses to use either one twice."""

    __tablename__ = "seat_assignments"
    __table_args__ = (
        ForeignKeyConstraint(
            ["plan_id", "room_id"],
            ["plan_rooms.plan_id", "plan_rooms.room_id"],
            ondelete="CASCADE",
        ),
        UniqueConstraint(
            "plan_id",
            "room_id",
            "row_number",
            "column_number",
            "seat_number",
            name="uq_seat_assignments_seat",
        ),
    )

    plan_id: Mapped[int] = mapped_column(primary_key=True)
    student_id: Mapped[int] = mapped_column(
        ForeignKey("students.id", ondelete="RESTRICT"), primary_key=True, index=True
    )
    room_id: Mapped[int]
    row_number: Mapped[int]
    column_number: Mapped[int]
    seat_number: Mapped[int]  # counted from the left of the bench
    paper_id: Mapped[int] = mapped_column(
        ForeignKey("papers.id", ondelete="CASCADE"), index=True
    )
    # Moved by hand, which a new plan would undo.
    is_moved: Mapped[bool] = mapped_column(default=False, server_default=false())
