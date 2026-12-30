"""Tables for exams and their routine.

Exam -> ExamDay -> Paper -> the batches and resitting students sitting it
"""

from datetime import date, time
from enum import StrEnum

from sqlalchemy import CheckConstraint, ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class ExamKind(StrEnum):
    INTERNAL = "internal"
    BOARD = "board"


class Exam(Base):
    """An exam period, such as "First Term 2026". It has one shift per day."""

    __tablename__ = "exams"
    __table_args__ = (
        CheckConstraint("kind IN ('internal', 'board')", name="kind"),
        # An internal exam belongs to a faculty. A board exam belongs to none.
        CheckConstraint(
            "(kind = 'internal') = (faculty_id IS NOT NULL)",
            name="faculty_matches_kind",
        ),
        # Normally two empty values never count as equal. Here they must, so that
        # two board exams can't have the same name.
        UniqueConstraint("faculty_id", "name", postgresql_nulls_not_distinct=True),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    faculty_id: Mapped[int | None] = mapped_column(
        ForeignKey("faculties.id", ondelete="RESTRICT")
    )
    kind: Mapped[str] = mapped_column(String(20))
    name: Mapped[str] = mapped_column(String(120))
    start_time: Mapped[time]


class ExamDay(Base):
    """One date of an exam. Rooms and the seat plan will belong to it."""

    __tablename__ = "exam_days"
    __table_args__ = (UniqueConstraint("exam_id", "held_on"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    exam_id: Mapped[int] = mapped_column(ForeignKey("exams.id", ondelete="RESTRICT"))
    held_on: Mapped[date]


class Paper(Base):
    """One question paper. Everyone sitting it must be kept apart."""

    __tablename__ = "papers"
    __table_args__ = (UniqueConstraint("exam_day_id", "subject"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    exam_day_id: Mapped[int] = mapped_column(
        ForeignKey("exam_days.id", ondelete="CASCADE")
    )
    subject: Mapped[str] = mapped_column(String(120))
    code: Mapped[str | None] = mapped_column(String(20))


class PaperBatch(Base):
    """A batch sitting a paper. Several batches can share one."""

    __tablename__ = "paper_batches"

    paper_id: Mapped[int] = mapped_column(
        ForeignKey("papers.id", ondelete="CASCADE"), primary_key=True
    )
    batch_id: Mapped[int] = mapped_column(
        ForeignKey("batches.id", ondelete="RESTRICT"), primary_key=True, index=True
    )


class PaperResit(Base):
    """A student of another batch who sits this paper again."""

    __tablename__ = "paper_resits"

    paper_id: Mapped[int] = mapped_column(
        ForeignKey("papers.id", ondelete="CASCADE"), primary_key=True
    )
    student_id: Mapped[int] = mapped_column(
        ForeignKey("students.id", ondelete="RESTRICT"), primary_key=True, index=True
    )


class ExamDayRoom(Base):
    """A room used on an exam date."""

    __tablename__ = "exam_day_rooms"

    exam_day_id: Mapped[int] = mapped_column(
        ForeignKey("exam_days.id", ondelete="CASCADE"), primary_key=True
    )
    room_id: Mapped[int] = mapped_column(
        ForeignKey("rooms.id", ondelete="RESTRICT"), primary_key=True, index=True
    )
