"""What the API accepts and returns for buildings and rooms.

The Update schemas work as in academic.py: None marks "not sent".
"""

from typing import Annotated

from pydantic import Field, StringConstraints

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
