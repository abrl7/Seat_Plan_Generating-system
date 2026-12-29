"""Tables for admin accounts and their logins."""

from datetime import datetime
from enum import StrEnum

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class Role(StrEnum):
    SUPER_ADMIN = "super_admin"
    FACULTY_ADMIN = "faculty_admin"


class User(Base):
    """An admin. Accounts are deactivated instead of deleted."""

    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("role IN ('super_admin', 'faculty_admin')", name="role"),
        # A faculty admin always has a faculty. A super admin never does.
        CheckConstraint(
            "(role = 'faculty_admin') = (faculty_id IS NOT NULL)",
            name="faculty_matches_role",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(254), unique=True)
    full_name: Mapped[str] = mapped_column(String(120))
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(20))
    faculty_id: Mapped[int | None] = mapped_column(
        ForeignKey("faculties.id", ondelete="RESTRICT"), index=True
    )
    is_active: Mapped[bool] = mapped_column(default=True)
    must_change_password: Mapped[bool] = mapped_column(default=True)
    failed_logins: Mapped[int] = mapped_column(default=0)
    locked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class LoginSession(Base):
    """One logged-in browser."""

    __tablename__ = "sessions"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    # Only a hash, so someone who reads this table can't use the logins in it.
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
