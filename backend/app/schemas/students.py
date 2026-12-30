"""What the API accepts and returns for students."""

from typing import Annotated

from pydantic import BaseModel, BeforeValidator, Field, StringConstraints

from app.schemas.common import Code, Email, Name, ReadModel, RequestModel, RowId

# Saved in capitals, so "bce-01" and "BCE-01" count as the same student.
RollNumber = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        to_upper=True,
        min_length=1,
        max_length=30,
        pattern=r"^[A-Za-z0-9./_-]+$",
    ),
]


def _blank_to_none(value: object) -> object:
    return None if isinstance(value, str) and not value.strip() else value


# An empty text box means "no email".
OptionalEmail = Annotated[Email | None, BeforeValidator(_blank_to_none)]


class StudentCreate(RequestModel):
    section_id: RowId
    roll_number: RollNumber
    full_name: Name
    email: OptionalEmail = None


class StudentUpdate(RequestModel):
    """None marks "not sent", as in the other Update schemas.

    Email is the exception: sending null or an empty text removes it.
    """

    section_id: RowId = None
    roll_number: RollNumber = None
    full_name: Name = None
    email: OptionalEmail = None
    is_active: bool = None


class StudentRead(ReadModel):
    section_id: int
    roll_number: str
    full_name: str
    email: str | None
    is_active: bool


class StudentListItem(StudentRead):
    """A student and where they belong, so a search result can show and link it."""

    section_name: str
    batch_id: int
    intake_year: int
    course_id: int
    course_code: str
    department_id: int
    faculty_id: int


class StudentPage(BaseModel):
    items: list[StudentListItem]
    total: int
    page: int
    page_size: int


class StudentRow(RequestModel):
    """One row of an imported file."""

    roll_number: RollNumber
    full_name: Name
    email: OptionalEmail = None
    section: Annotated[Code | None, BeforeValidator(_blank_to_none)] = None


class StudentImport(RequestModel):
    # The browser reads the file and sends its text. A normal file upload would be
    # a form, which other websites can also send. See test_auth.py.
    csv_text: Annotated[str, Field(max_length=1_000_000)]
    # False only checks the file and returns a preview.
    save: bool


class RowError(BaseModel):
    row: int
    message: str


class ImportedStudent(BaseModel):
    roll_number: str
    full_name: str
    email: str | None
    section_name: str


class FieldChange(BaseModel):
    field: str
    old: str | None
    new: str


class ChangedStudent(BaseModel):
    roll_number: str
    full_name: str
    changes: list[FieldChange]


class ImportReport(BaseModel):
    saved: bool
    errors: list[RowError]
    new: list[ImportedStudent]
    changed: list[ChangedStudent]
    unchanged: int
    ignored_columns: list[str]
