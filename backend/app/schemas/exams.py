"""What the API accepts and returns for exams and their routine."""

from datetime import date, time
from typing import Annotated

from pydantic import BaseModel, Field

from app.models import ExamKind
from app.schemas.common import Name, OptionalCode, ReadModel, RequestModel, RowId

# The limits only catch typing mistakes, such as the year 0206.
ExamDate = Annotated[date, Field(ge=date(2000, 1, 1), le=date(2100, 12, 31))]
BatchIds = Annotated[list[RowId], Field(min_length=1, max_length=200)]


class ExamCreate(RequestModel):
    name: Name
    kind: ExamKind = ExamKind.INTERNAL
    faculty_id: RowId | None = None
    start_time: time


class ExamUpdate(RequestModel):
    """The kind and faculty can't change, because the batches depend on them."""

    name: Name = None
    start_time: time = None


class ExamRead(ReadModel):
    name: str
    kind: ExamKind
    faculty_id: int | None
    start_time: time


class ExamDayCreate(RequestModel):
    exam_id: RowId
    held_on: ExamDate


class ExamDayUpdate(RequestModel):
    held_on: ExamDate


class ExamDayRead(ReadModel):
    exam_id: int
    held_on: date


class PaperCreate(RequestModel):
    exam_day_id: RowId
    subject: Name
    code: OptionalCode = None
    batch_ids: BatchIds


class PaperUpdate(RequestModel):
    """Sending null or an empty text as the code removes it."""

    subject: Name = None
    code: OptionalCode = None
    batch_ids: BatchIds = None


class PaperRead(ReadModel):
    exam_day_id: int
    subject: str
    code: str | None


class ExamBatch(BaseModel):
    id: int
    course_code: str
    intake_year: int
    student_count: int


class RoutinePaper(PaperRead):
    batches: list[ExamBatch]
    resit_count: int


class Clash(BaseModel):
    """A student with more than one paper on the same date."""

    student_id: int
    roll_number: str
    full_name: str
    subjects: list[str]


class RoutineDay(ExamDayRead):
    papers: list[RoutinePaper]
    clashes: list[Clash]


class ResitCreate(RequestModel):
    student_id: RowId


class PaperStudent(BaseModel):
    id: int
    roll_number: str
    full_name: str
    is_active: bool
    course_code: str
    intake_year: int
    section_name: str


class PaperStudents(PaperRead):
    """A paper with everyone sitting it."""

    exam_id: int
    exam_name: str
    held_on: date
    resits: list[PaperStudent]
    students: list[PaperStudent]
    clashes: list[Clash]
