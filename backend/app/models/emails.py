"""Tables for sending emails.

The website only adds rows to "emails". A separate program, the worker, sends them.
"""

from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class Email(Base):
    """One email to a student about their seat, or a reminder to an admin.

    waiting -> sending -> sent, or failed. Rows are kept, so we know what a student
    was told and can write again if it changes.
    """

    __tablename__ = "emails"
    __table_args__ = (
        CheckConstraint(
            "status IN ('waiting', 'sending', 'sent', 'failed')", name="status"
        ),
        CheckConstraint(
            "(student_id IS NULL) = (plan_version IS NULL)", name="student_has_plan"
        ),
        # The worker looks for these every few seconds. A partial index stays small,
        # because it leaves out the thousands that were already sent.
        Index(
            "ix_emails_unfinished",
            "id",
            postgresql_where=text("status IN ('waiting', 'sending')"),
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    exam_day_id: Mapped[int] = mapped_column(
        ForeignKey("exam_days.id", ondelete="CASCADE"), index=True
    )
    # Reminders to admins have no student and no plan.
    student_id: Mapped[int | None] = mapped_column(
        ForeignKey("students.id", ondelete="CASCADE"), index=True
    )
    # The version of the seat plan. Once the plan changes, a waiting email is wrong
    # and is never sent.
    plan_version: Mapped[UUID | None]
    # Where emails went at that time: "files", "test" or "students" (see config.py).
    # A trial run must not count as having told the students.
    mode: Mapped[str] = mapped_column(String(10))
    address: Mapped[str] = mapped_column(String(254))
    subject: Mapped[str] = mapped_column(Text)
    body: Mapped[str] = mapped_column(Text)
    # Only the paper, time and seat. Another text means the student needs a new email.
    details: Mapped[str] = mapped_column(Text)

    status: Mapped[str] = mapped_column(String(10), default="waiting")
    attempts: Mapped[int] = mapped_column(default=0)
    # Not before this time: waiting emails are tried again a while after a problem.
    send_after: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    error: Mapped[str | None] = mapped_column(Text)


class EmailTimer(Base):
    """When the emails of an exam date go out, and what the timer already did.

    A date without a row uses the usual time.
    """

    __tablename__ = "email_timers"
    __table_args__ = (
        CheckConstraint("done_stage IN ('first', 'urgent', 'due')", name="done_stage"),
    )

    exam_day_id: Mapped[int] = mapped_column(
        ForeignKey("exam_days.id", ondelete="CASCADE"), primary_key=True
    )
    chosen_time: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # The last stage that was handled, and the sending time it belonged to.
    done_stage: Mapped[str | None] = mapped_column(String(10))
    done_for: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # At the sending time, the plan wasn't ready.
    was_missed: Mapped[bool] = mapped_column(default=False)


class WorkerStatus(Base):
    """A single row, so the website can show whether the worker is running."""

    __tablename__ = "worker_status"
    __table_args__ = (CheckConstraint("id = 1", name="single_row"),)

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=False)
    seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    mode: Mapped[str] = mapped_column(String(10))
    # Why nothing can be sent at the moment, such as a wrong password.
    problem: Mapped[str | None] = mapped_column(Text)
