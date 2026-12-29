"""Importing every table here lets Alembic find them all."""

from app.models.academic import Batch, Course, Department, Faculty, Section
from app.models.accounts import LoginSession, Role, User

__all__ = [
    "Batch",
    "Course",
    "Department",
    "Faculty",
    "LoginSession",
    "Role",
    "Section",
    "User",
]
