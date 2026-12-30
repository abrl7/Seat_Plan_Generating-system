"""A published seat plan as data for printing, and as an Excel file.

Only published plans leave the app. A draft can still change, so a printed one
could send students to the wrong seat.
"""

from collections import Counter, defaultdict
from io import BytesIO

from openpyxl import Workbook
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
from openpyxl.styles import Font
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.errors import ConflictError, NotFoundError
from app.models import (
    Batch,
    Course,
    Exam,
    ExamDay,
    Paper,
    PlanRoom,
    SeatAssignment,
    SeatPlan,
    Section,
    Student,
)
from app.services import layouts, plans


def read_published(db: Session, day: ExamDay) -> dict:
    """Every room with its benches and students, sorted by roll number."""
    plan = db.scalar(select(SeatPlan).where(SeatPlan.exam_day_id == day.id))
    if plan is None:
        raise NotFoundError("This date has no seat plan.")
    if plan.published_at is None:
        raise ConflictError("Publish the seat plan before you print or export it.")
    exam = db.get(Exam, day.exam_id)
    benches_of = {
        room.room_id: room.benches
        for room in db.scalars(select(PlanRoom).where(PlanRoom.plan_id == plan.id))
    }
    labels_of = {
        room_id: layouts.label_benches(benches)
        for room_id, benches in benches_of.items()
    }
    seats_of = defaultdict(list)
    for row in db.execute(
        select(
            SeatAssignment.room_id,
            SeatAssignment.row_number,
            SeatAssignment.column_number,
            SeatAssignment.seat_number,
            SeatAssignment.paper_id,
            Student.id.label("student_id"),
            Student.roll_number,
            Student.full_name,
            Student.email,
            Course.code.label("course_code"),
            Batch.intake_year,
            Section.name.label("section_name"),
        )
        .join(Student, SeatAssignment.student_id == Student.id)
        .join(Section, Student.section_id == Section.id)
        .join(Batch, Section.batch_id == Batch.id)
        .join(Course, Batch.course_id == Course.id)
        .where(SeatAssignment.plan_id == plan.id)
        .order_by(Student.roll_number)
    ).mappings():
        position = row["row_number"], row["column_number"]
        seats_of[row["room_id"]].append(
            {**row, "bench": labels_of[row["room_id"]][position]}
        )
    papers = db.scalars(
        select(Paper).where(Paper.exam_day_id == day.id).order_by(Paper.subject)
    )
    return {
        "exam_id": exam.id,
        "exam_name": exam.name,
        "start_time": exam.start_time,
        "held_on": day.held_on,
        "is_outdated": plans.is_outdated(db, day, plan),
        "papers": [
            {"id": paper.id, "subject": paper.subject, "code": paper.code}
            for paper in papers
        ],
        # Rooms without students don't need a page.
        "rooms": [
            {**room, "benches": benches_of[room["id"]], "seats": seats_of[room["id"]]}
            for room in plans.list_rooms(db, plan)
            if seats_of[room["id"]]
        ],
    }


def make_workbook(data: dict) -> bytes:
    """An Excel file with a sheet of students and a sheet of rooms."""
    papers = {paper["id"]: paper for paper in data["papers"]}
    workbook = Workbook()

    students = workbook.active
    students.title = "Students"
    _fill_sheet(
        students,
        [
            "Roll number", "Name", "Course", "Intake", "Section", "Paper", "Paper code",
            "Building", "Room", "Bench", "Seat",
        ],
        sorted(
            [
                seat["roll_number"],
                seat["full_name"],
                seat["course_code"],
                seat["intake_year"],
                seat["section_name"],
                papers[seat["paper_id"]]["subject"],
                papers[seat["paper_id"]]["code"] or "",
                room["building_name"],
                room["name"],
                seat["bench"],
                seat["seat_number"],
            ]
            for room in data["rooms"]
            for seat in room["seats"]
        ),
    )  # fmt: skip

    counts = []
    for room in data["rooms"]:
        students_with = Counter(seat["paper_id"] for seat in room["seats"])
        counts.append(
            [
                room["building_name"],
                room["name"],
                room["floor"],
                *(students_with[paper_id] for paper_id in papers),
                len(room["seats"]),
            ]
        )
    subjects = [paper["subject"] for paper in papers.values()]
    _fill_sheet(
        workbook.create_sheet("Rooms"),
        ["Building", "Room", "Floor", *subjects, "Students"],
        counts,
    )
    file = BytesIO()
    workbook.save(file)
    return file.getvalue()


def _fill_sheet(sheet: Worksheet, headings: list[str], rows: list[list]) -> None:
    for row_number, row in enumerate([headings, *rows], start=1):
        for column, value in enumerate(row, start=1):
            cell = sheet.cell(row_number, column)
            if isinstance(value, str):
                cell.value = ILLEGAL_CHARACTERS_RE.sub("", value)
                # Always text. A name that starts with "=" must not become a
                # formula, and roll number 007 must not become 7.
                cell.data_type = "s"
                cell.number_format = "@"
            else:
                cell.value = value
    for column, cells in enumerate(zip(headings, *rows, strict=True), start=1):
        sheet.cell(1, column).font = Font(bold=True)
        longest = max(len(str(value)) for value in cells)
        sheet.column_dimensions[get_column_letter(column)].width = min(longest, 50) + 3
    sheet.freeze_panes = "A2"  # the headings stay in view
    sheet.auto_filter.ref = sheet.dimensions
