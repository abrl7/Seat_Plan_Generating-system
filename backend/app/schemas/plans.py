"""What the API accepts and returns for seat plans."""

from datetime import date, datetime, time
from uuid import UUID

from pydantic import BaseModel

from app.schemas.common import RequestModel, RowId
from app.services.seating import FillOrder, Rule


class PlanSettings(RequestModel):
    """The defaults are the usual way of seating. An empty request uses them all."""

    fill_order: FillOrder = FillOrder.COLUMN
    side_rule: Rule = Rule.NEVER
    front_rule: Rule = Rule.AVOID
    diagonal_rule: Rule = Rule.ALLOW
    leave_gap: bool = False
    use_all_rooms: bool = False


class PlanVersion(RequestModel):
    """The version of the plan that the admin is looking at."""

    version: UUID


class SeatChoice(PlanVersion):
    room_id: RowId
    row_number: RowId
    column_number: RowId
    seat_number: RowId


class MoveResult(BaseModel):
    # Roll numbers of moved students who now have the same paper as a neighbour.
    same_paper: list[str]


class FoundSeat(BaseModel):
    student_id: int
    roll_number: str
    full_name: str
    subject: str
    room_id: int
    room_name: str
    building_code: str
    bench: str  # as printed on the plan, such as "B2"
    seat_number: int


class SeatSearch(BaseModel):
    total: int
    items: list[FoundSeat]  # only the first ones


class ProblemCount(BaseModel):
    """How many pairs of neighbours have the same paper although they shouldn't."""

    never: int
    avoid: int


class PlanPaper(BaseModel):
    id: int
    subject: str
    code: str | None
    student_count: int


class PlanRoomName(BaseModel):
    id: int
    name: str
    building_code: str


class PlanRoomChoice(PlanRoomName):
    is_empty: bool  # nobody sits there


class PlanRoomSummary(PlanRoomName):
    student_count: int
    problems: ProblemCount


class PlanBench(BaseModel):
    row_number: int
    column_number: int
    seats: int
    is_broken: bool


class MapSeat(BaseModel):
    """A taken seat on the small map of a room. Without the student."""

    row_number: int
    column_number: int
    seat_number: int
    paper_id: int


class PlanRoomMap(PlanRoomSummary):
    benches: list[PlanBench]
    seats: list[MapSeat]


class PlanRead(BaseModel):
    version: UUID
    created_at: datetime
    published_at: datetime | None
    is_outdated: bool
    to_seat: int  # students who have a paper but no seat
    to_remove: int  # students who have a seat but no paper
    moved_count: int  # students moved by hand
    settings: PlanSettings
    problems: ProblemCount
    papers: list[PlanPaper]
    rooms: list[PlanRoomMap]


class PlanSeat(BaseModel):
    row_number: int
    column_number: int
    seat_number: int
    paper_id: int
    student_id: int
    roll_number: str
    full_name: str
    broken_rule: Rule | None  # the strictest rule that this seat breaks


class PlanRoomRead(PlanRoomSummary):
    """One room of a plan, with every bench and every student."""

    exam_id: int
    exam_name: str
    held_on: date
    version: UUID
    is_published: bool
    is_outdated: bool
    rooms: list[PlanRoomChoice]  # every room of the plan
    papers: list[PlanPaper]
    benches: list[PlanBench]
    seats: list[PlanSeat]


class PrintPaper(BaseModel):
    id: int
    subject: str
    code: str | None


class PrintSeat(BaseModel):
    row_number: int
    column_number: int
    seat_number: int
    bench: str
    paper_id: int
    roll_number: str
    full_name: str


class PrintRoom(PlanRoomName):
    floor: int
    building_name: str
    benches: list[PlanBench]
    seats: list[PrintSeat]


class PlanPrint(BaseModel):
    """A published plan with everything the printed pages need."""

    exam_id: int
    exam_name: str
    start_time: time
    held_on: date
    is_outdated: bool
    papers: list[PrintPaper]
    rooms: list[PrintRoom]
