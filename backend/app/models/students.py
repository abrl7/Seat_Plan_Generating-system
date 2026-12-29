"""The students table."""

from sqlalchemy import ForeignKey, String, true
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class Student(Base):
    """A student stays in the database after leaving, but is no longer active.

    Old seat plans must still show who sat where.
    """

    __tablename__ = "students"

    id: Mapped[int] = mapped_column(primary_key=True)
    # RESTRICT also protects batches. Deleting a batch deletes its sections, and
    # that fails as soon as one of them has a student.
    section_id: Mapped[int] = mapped_column(
        ForeignKey("sections.id", ondelete="RESTRICT"), index=True
    )
    # Text, not a number: "007" must not become 7, and it may contain letters.
    roll_number: Mapped[str] = mapped_column(String(30), unique=True)
    full_name: Mapped[str] = mapped_column(String(120))
    # Any number of students can have no email, because PostgreSQL never treats
    # two NULLs as duplicates.
    email: Mapped[str | None] = mapped_column(String(254), unique=True)
    is_active: Mapped[bool] = mapped_column(default=True, server_default=true())
