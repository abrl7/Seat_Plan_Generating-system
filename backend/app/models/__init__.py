"""Importing every table here lets Alembic find them all."""

from app.models.academic import Batch, Course, Department, Faculty, Section
from app.models.accounts import LoginSession, Role, User
from app.models.students import Student
from app.models.venues import Bench, Building, Room

__all__ = [
    "Batch",
    "Bench",
    "Building",
    "Course",
    "Department",
    "Faculty",
    "LoginSession",
    "Role",
    "Room",
    "Section",
    "Student",
    "User",
]
