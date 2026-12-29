"""Importing every table here lets Alembic find them all."""

from app.models.academic import Batch, Course, Department, Faculty, Section
from app.models.accounts import LoginSession, Role, User
from app.models.venues import Building, Room

__all__ = [
    "Batch",
    "Building",
    "Course",
    "Department",
    "Faculty",
    "LoginSession",
    "Role",
    "Room",
    "Section",
    "User",
]
