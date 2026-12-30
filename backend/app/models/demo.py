"""Marks a database that belongs to a public demo."""

from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class DemoState(Base):
    """One row in a demo's database, and none in any other.

    The demo deletes all data every day. It does so only where it finds this row.
    """

    __tablename__ = "demo_state"
    __table_args__ = (CheckConstraint("id = 1", name="single_row"),)

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=False)
    # Empty until the example data is complete.
    reset_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
