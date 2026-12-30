"""Importing every table here lets Alembic find them all."""

from app.models.academic import Batch, Course, Department, Faculty, Section
from app.models.accounts import LoginSession, Role, User
from app.models.demo import DemoState
from app.models.emails import Email, EmailTimer, WorkerStatus
from app.models.exams import (
    Exam,
    ExamDay,
    ExamDayRoom,
    ExamKind,
    Paper,
    PaperBatch,
    PaperResit,
)
from app.models.plans import PlanRoom, SeatAssignment, SeatPlan
from app.models.students import Student
from app.models.venues import Bench, Building, Room

__all__ = [
    "Batch",
    "Bench",
    "Building",
    "Course",
    "DemoState",
    "Department",
    "Email",
    "EmailTimer",
    "Exam",
    "ExamDay",
    "ExamDayRoom",
    "ExamKind",
    "Faculty",
    "LoginSession",
    "Paper",
    "PaperBatch",
    "PaperResit",
    "PlanRoom",
    "Role",
    "Room",
    "SeatAssignment",
    "SeatPlan",
    "Section",
    "Student",
    "User",
    "WorkerStatus",
]
