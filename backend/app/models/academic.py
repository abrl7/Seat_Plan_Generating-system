"""Tables for the university structure.

Faculty -> Department -> Course -> Batch -> Section

Each table stores only its direct parent. A section's faculty, for example, is
found by following the chain upwards, so no fact is stored twice.
"""

from sqlalchemy import ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base

# RESTRICT: PostgreSQL refuses to delete a parent that still has children.
# PostgreSQL doesn't index foreign keys by itself. Each UniqueConstraint below
# that starts with the parent's id also works as an index for finding children.


class Faculty(Base):
    __tablename__ = "faculties"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120), unique=True)
    code: Mapped[str] = mapped_column(String(20), unique=True)


class Department(Base):
    __tablename__ = "departments"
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


class Course(Base):
    """A full degree programme, such as BE Computer. Not a subject."""

    __tablename__ = "courses"
    __table_args__ = (UniqueConstraint("department_id", "name"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    department_id: Mapped[int] = mapped_column(
        ForeignKey("departments.id", ondelete="RESTRICT")
    )
    name: Mapped[str] = mapped_column(String(120))
    code: Mapped[str] = mapped_column(String(20), unique=True)


class Batch(Base):
    """The students who joined a course in the same year."""

    __tablename__ = "batches"
    __table_args__ = (UniqueConstraint("course_id", "intake_year"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    course_id: Mapped[int] = mapped_column(
        ForeignKey("courses.id", ondelete="RESTRICT")
    )
    intake_year: Mapped[int]


class Section(Base):
    """Every batch has at least one, even when it isn't split into groups."""

    __tablename__ = "sections"
    __table_args__ = (UniqueConstraint("batch_id", "name"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    # CASCADE, unlike the others: a batch always has a section, so RESTRICT
    # would make every batch impossible to delete.
    batch_id: Mapped[int] = mapped_column(ForeignKey("batches.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(String(20))
