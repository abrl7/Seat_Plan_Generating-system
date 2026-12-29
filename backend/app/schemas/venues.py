"""What the API accepts and returns for buildings, rooms and layouts.

The Update schemas work as in academic.py: None marks "not sent".
"""

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.schemas.common import Code, Name, ReadModel, RequestModel, RowId

RoomName = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40)
]
Floor = Annotated[int, Field(ge=-5, le=100)]


class BuildingCreate(RequestModel):
    faculty_id: RowId
    name: Name
    code: Code


class BuildingUpdate(RequestModel):
    name: Name = None
    code: Code = None


class BuildingRead(ReadModel):
    faculty_id: int
    name: str
    code: str


class RoomCreate(RequestModel):
    building_id: RowId
    name: RoomName
    floor: Floor


class RoomUpdate(RequestModel):
    name: RoomName = None
    floor: Floor = None


class RoomRead(ReadModel):
    building_id: int
    name: str
    floor: int


MAX_ROWS = 30
MAX_COLUMNS = 20
MAX_SEATS = 6


class BenchData(RequestModel):
    """Used in both directions, because a bench looks the same coming and going."""

    model_config = ConfigDict(from_attributes=True)

    row_number: Annotated[int, Field(ge=1, le=MAX_ROWS)]
    column_number: Annotated[int, Field(ge=1, le=MAX_COLUMNS)]
    seats: Annotated[int, Field(ge=1, le=MAX_SEATS)]
    is_broken: bool = False


class LayoutUpdate(RequestModel):
    # The version this layout was based on, so we notice if it changed since.
    version: Annotated[int, Field(ge=0)]
    benches: Annotated[list[BenchData], Field(max_length=MAX_ROWS * MAX_COLUMNS)]


class LayoutRead(BaseModel):
    version: int
    benches: list[BenchData]
