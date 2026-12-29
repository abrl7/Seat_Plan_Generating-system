"""What the API accepts and returns for students."""

from typing import Annotated

from pydantic import BaseModel, BeforeValidator, StringConstraints

from app.schemas.common import Email, Name, ReadModel, RequestModel, RowId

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
# An empty text box means "no email".
OptionalEmail = Annotated[
    Email | None,
    BeforeValidator(lambda value: None if value == "" else value),
]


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
