"""Importing a batch's students from a CSV file.

The same code runs for the preview and for saving, so the preview can't promise
something that saving doesn't do. Either every row is saved or none.
"""

import csv
import io
import re

from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.errors import BadRequestError
from app.models import Batch, Section, Student
from app.schemas.students import StudentRow
from app.services import crud

MAX_ROWS = 2000

# Spellings we accept for each column, after _clean_heading.
HEADINGS = {
    "roll_number": "roll_number",
    "roll_no": "roll_number",
    "roll": "roll_number",
    "full_name": "full_name",
    "name": "full_name",
    "student_name": "full_name",
    "email": "email",
    "e_mail": "email",
    "email_address": "email",
    "section": "section",
}
LABELS = {
    "roll_number": "roll number",
    "full_name": "name",
    "email": "email",
    "section": "section",
}


def import_students(db: Session, batch: Batch, text: str, *, save: bool) -> dict:
    """Check the file, and save it if asked to and if no row has a problem.

    An empty cell never erases anything. It means "not known", so an existing
    student keeps their email and section.
    """
    rows, ignored_columns = _read_file(text)
    sections = {
        section.name: section
        for section in db.scalars(select(Section).where(Section.batch_id == batch.id))
    }
    section_names = {section.id: name for name, section in sections.items()}

    checked, errors = _check_rows(rows, sections)

    # Look up all students with two queries, not one per row.
    rolls = [row.roll_number for _, row in checked]
    emails = [row.email for _, row in checked if row.email]
    existing = {
        student.roll_number: student
        for student in db.scalars(select(Student).where(Student.roll_number.in_(rolls)))
    }
    email_owners = {
        student.email: student.roll_number
        for student in db.scalars(select(Student).where(Student.email.in_(emails)))
    }
    new_emails = {row.roll_number: row.email for _, row in checked if row.email}

    new, changed, unchanged = [], [], 0
    updates = []  # (student, new values)
    for row_number, row in checked:
        student = existing.get(row.roll_number)
        if student and student.section_id not in section_names:
            errors.append(
                {
                    "row": row_number,
                    "message": f"{row.roll_number} is already in another batch.",
                }
            )
            continue

        # Someone else has this email, unless this file also gives them a new one.
        owner = email_owners.get(row.email)
        if owner not in (None, row.roll_number):
            if new_emails.get(owner, row.email) == row.email:
                errors.append(
                    {
                        "row": row_number,
                        "message": f"Another student already has the email {row.email}.",
                    }
                )
                continue

        section = sections.get(row.section)
        if student is None:
            if section is None and len(sections) == 1:
                section = next(iter(sections.values()))
            if section is None:
                errors.append({"row": row_number, "message": "The section is missing."})
                continue
            new.append(
                {
                    "roll_number": row.roll_number,
                    "full_name": row.full_name,
                    "email": row.email,
                    "section_id": section.id,
                }
            )
            continue

        values = {"full_name": row.full_name}
        if row.email:
            values["email"] = row.email
        if section:
            values["section_id"] = section.id
        values = {
            field: value
            for field, value in values.items()
            if value != getattr(student, field)
        }
        if not values:
            unchanged += 1
            continue
        updates.append((student, values))
        changed.append(
            {
                "roll_number": student.roll_number,
                "full_name": student.full_name,
                "changes": [
                    _describe_change(student, field, value, section_names)
                    for field, value in values.items()
                ],
            }
        )

    will_save = save and not errors
    if will_save:
        _save(db, new, updates)
    return {
        "saved": will_save,
        "errors": sorted(errors, key=lambda error: error["row"]),
        "new": [
            {**student, "section_name": section_names[student["section_id"]]}
            for student in new
        ],
        "changed": changed,
        "unchanged": unchanged,
        "ignored_columns": ignored_columns,
    }


def _check_rows(
    rows: list[tuple[int, dict | None]], sections: dict[str, Section]
) -> tuple[list[tuple[int, StudentRow]], list[dict]]:
    """Find every problem that shows without looking at the saved students."""
    checked, errors = [], []
    first_seen = {}  # roll numbers and emails, and the row they were first in
    for row_number, cells in rows:
        problems = []
        if cells is None:
            problems.append(
                "This row has more columns than the headings. Look for an extra comma."
            )
        else:
            try:
                row = StudentRow(**cells)
            except ValidationError as error:
                problems += [_explain(item) for item in error.errors()]
            else:
                problems += _check_row(row, row_number, sections, first_seen)
        errors += [{"row": row_number, "message": problem} for problem in problems]
        if not problems:
            checked.append((row_number, row))
    return checked, errors


def _check_row(
    row: StudentRow, row_number: int, sections: dict[str, Section], first_seen: dict
) -> list[str]:
    problems = []
    if row.section and row.section not in sections:
        names = ", ".join(sorted(sections))
        problems.append(
            f'Section "{row.section}" doesn\'t exist in this batch. It has: {names}.'
        )
    for label, value in (("roll number", row.roll_number), ("email", row.email)):
        if value is None:
            continue
        first_row = first_seen.setdefault((label, value), row_number)
        if first_row != row_number:
            problems.append(f"Same {label} as row {first_row}: {value}.")
    return problems


def _save(db: Session, new: list[dict], updates: list[tuple[Student, dict]]) -> None:
    with crud.saving(db):
        # Two students can swap emails. Clearing the old ones first stops the
        # database from seeing the same email twice halfway through.
        for student, values in updates:
            if "email" in values:
                student.email = None
        db.flush()
        for student, values in updates:
            for field, value in values.items():
                setattr(student, field, value)
        db.flush()
        db.add_all(Student(**values) for values in new)


def _describe_change(
    student: Student, field: str, value: str | int, section_names: dict[int, str]
) -> dict:
    old = getattr(student, field)
    if field == "section_id":
        return {
            "field": "section",
            "old": section_names[old],
            "new": section_names[value],
        }
    return {"field": LABELS[field], "old": old, "new": value}


def _read_file(text: str) -> tuple[list[tuple[int, dict | None]], list[str]]:
    """Return the rows with their row numbers in Excel, and the unused columns.

    A row with too many cells is returned as None.
    """
    text = text.removeprefix("\ufeff")  # an invisible mark that Excel adds
    if "\x00" in text:
        raise BadRequestError("This is not a CSV file.")
    if not text.strip():
        raise BadRequestError("The file is empty.")

    # In some countries, Excel separates the columns with semicolons.
    first_line = text.lstrip().splitlines()[0]
    delimiter = max(",;\t", key=first_line.count)
    reader = csv.reader(
        io.StringIO(text, newline=""), delimiter=delimiter, strict=True
    )
    try:
        table = [(number, cells) for number, cells in enumerate(reader, start=1)]
    except csv.Error as error:
        raise BadRequestError(
            f"The file can't be read near line {reader.line_num}. Look for a "
            'misplaced quotation mark (").'
        ) from error

    # Rows without any text are skipped, but still counted, as in Excel.
    table = [(number, cells) for number, cells in table if any(map(str.strip, cells))]
    if not table:
        raise BadRequestError("The file is empty.")
    (_, headings), *data = table
    columns, ignored = _match_columns(headings)
    if not data:
        raise BadRequestError("The file has headings, but no students.")
    if len(data) > MAX_ROWS:
        raise BadRequestError(f"A file can have at most {MAX_ROWS} students.")

    rows = []
    for number, cells in data:
        row = {
            field: cells[index] if index < len(cells) else ""
            for index, field in columns.items()
        }
        # With too many cells, we can't tell which column each one belongs to.
        has_extra = any(map(str.strip, cells[len(headings) :]))
        rows.append((number, None if has_extra else row))
    return rows, ignored


def _match_columns(headings: list[str]) -> tuple[dict[int, str], list[str]]:
    """Return which field each column holds, and the headings we don't use."""
    columns, ignored = {}, []
    for index, heading in enumerate(headings):
        field = HEADINGS.get(_clean_heading(heading))
        if field in columns.values():
            raise BadRequestError(f"Two columns hold the {LABELS[field]}.")
        if field:
            columns[index] = field
        elif heading.strip():
            ignored.append(heading.strip())
    for field in ("roll_number", "full_name"):
        if field not in columns.values():
            raise BadRequestError(
                f'There is no "{field}" column. The first row must hold the headings: '
                "roll_number, full_name, email, section."
            )
    return columns, ignored


def _clean_heading(heading: str) -> str:
    """'Roll No.' -> 'roll_no'"""
    return re.sub(r"[^a-z]+", "_", heading.lower()).strip("_")


def _explain(error: dict) -> str:
    """Turn one of Pydantic's errors into something an admin can act on."""
    field, value = error["loc"][0], error["input"]
    if not value.strip():
        return f"The {LABELS[field]} is missing."
    if field == "roll_number" and re.fullmatch(r"\s*[\d.]+E\+\d+\s*", value, re.I):
        return (
            f"Excel shortened this roll number to {value}. Format the column as Text "
            "and enter it again."
        )
    if field == "roll_number":
        return (
            f'"{value}" can\'t be a roll number. Use up to 30 letters, numbers and '
            ". / _ - without spaces."
        )
    if field == "full_name":
        return "The name is longer than 120 characters."
    return f'"{value}" is not a valid {LABELS[field]}.'
