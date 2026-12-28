"""What the API accepts and returns for the university structure.

Each table has three schemas:
  Create - needed to add a row
  Update - every field optional, so a request sends only what changes
  Read   - what the API returns
"""

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

Name = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)
]
# Saved in capitals, so "bce" and "BCE" count as the same code.
Code = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        to_upper=True,
        min_length=1,
        max_length=20,
        pattern=r"^[A-Za-z0-9-]+$",
    ),
]
# Wide enough for both AD (2023) and BS (2080) years.
Year = Annotated[int, Field(ge=1950, le=2150)]
# The largest number a PostgreSQL integer column can hold.
MAX_ID = 2_147_483_647
RowId = Annotated[int, Field(ge=1, le=MAX_ID)]


class RequestModel(BaseModel):
    # Reject unknown fields, so a misspelled one isn't silently ignored.
    model_config = ConfigDict(extra="forbid")


class ReadModel(BaseModel):
    # Allows building the response straight from a database row.
    model_config = ConfigDict(from_attributes=True)

    id: int


# In the Update schemas, None only marks "not sent". The types don't allow None,
# so a request can't blank out a field by sending null.


class FacultyCreate(RequestModel):
    name: Name
    code: Code


class FacultyUpdate(RequestModel):
    name: Name = None
    code: Code = None


class FacultyRead(ReadModel):
    name: str
    code: str


class DepartmentCreate(RequestModel):
    faculty_id: RowId
    name: Name
    code: Code


class DepartmentUpdate(RequestModel):
    name: Name = None
    code: Code = None


class DepartmentRead(ReadModel):
    faculty_id: int
    name: str
    code: str


class CourseCreate(RequestModel):
    department_id: RowId
    name: Name
    code: Code


class CourseUpdate(RequestModel):
    name: Name = None
    code: Code = None


class CourseRead(ReadModel):
    department_id: int
    name: str
    code: str


class BatchCreate(RequestModel):
    course_id: RowId
    intake_year: Year


class BatchUpdate(RequestModel):
    intake_year: Year = None


class BatchRead(ReadModel):
    course_id: int
    intake_year: int


class SectionCreate(RequestModel):
    batch_id: RowId
    name: Code


class SectionUpdate(RequestModel):
    name: Code = None


class SectionRead(ReadModel):
    batch_id: int
    name: str
