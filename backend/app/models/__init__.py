"""Importing every table here lets Alembic find them all."""

from app.models.academic import Batch, Course, Department, Faculty, Section

__all__ = ["Batch", "Course", "Department", "Faculty", "Section"]
