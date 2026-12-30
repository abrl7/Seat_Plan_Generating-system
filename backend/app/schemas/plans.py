"""What the API accepts and returns for seat plans."""

from datetime import date, datetime

from pydantic import BaseModel

from app.schemas.common import RequestModel
from app.services.seating import FillOrder, Rule


class PlanSettings(RequestModel):
    """The defaults are the usual way of seating. An empty request uses them all."""

    fill_order: FillOrder = FillOrder.COLUMN
    side_rule: Rule = Rule.NEVER
    front_rule: Rule = Rule.AVOID
    diagonal_rule: Rule = Rule.ALLOW
    leave_gap: bool = False
    use_all_rooms: bool = False


class ProblemCount(BaseModel):
    """How many pairs of neighbours have the same paper although they shouldn't."""

    never: int
    avoid: int


class PlanPaper(BaseModel):
    id: int
    subject: str
    code: str | None
    student_count: int


class PlanRoomSummary(BaseModel):
    id: int
    name: str
    building_code: str
    student_count: int
    problems: ProblemCount


class PlanRead(BaseModel):
    created_at: datetime
    is_outdated: bool
    settings: PlanSettings
    problems: ProblemCount
    rooms: list[PlanRoomSummary]


class PlanBench(BaseModel):
    row_number: int
    column_number: int
    seats: int
    is_broken: bool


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
    is_outdated: bool
    papers: list[PlanPaper]
    benches: list[PlanBench]
    seats: list[PlanSeat]
