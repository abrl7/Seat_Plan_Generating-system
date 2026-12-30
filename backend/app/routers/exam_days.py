"""Exam date endpoints. The routine in exams.py lists them."""

from fastapi import APIRouter, status

from app.models import Exam, ExamDay
from app.routers.common import CurrentUser, DbSession, PathId
from app.schemas.exams import (
    DayDetails,
    DayRoomsUpdate,
    ExamDayCreate,
    ExamDayRead,
    ExamDayUpdate,
)
from app.schemas.plans import PlanRead, PlanRoomRead, PlanSettings
from app.services import crud, exam_rooms, exams, permissions, plans
from app.services.seating import Settings

router = APIRouter(prefix="/exam-days", tags=["exam days"])


@router.post("", status_code=status.HTTP_201_CREATED)
def create_exam_day(
    data: ExamDayCreate, user: CurrentUser, db: DbSession
) -> ExamDayRead:
    permissions.get_row(db, user, Exam, data.exam_id)
    return crud.create_row(db, ExamDay(**data.model_dump()))


@router.patch("/{day_id}")
def update_exam_day(
    day_id: PathId, data: ExamDayUpdate, user: CurrentUser, db: DbSession
) -> ExamDayRead:
    permissions.get_row(db, user, ExamDay, day_id)
    return exams.move_day(db, day_id, data.held_on)


@router.delete("/{day_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_exam_day(day_id: PathId, user: CurrentUser, db: DbSession) -> None:
    permissions.get_row(db, user, ExamDay, day_id)
    crud.delete_row(db, ExamDay, day_id, in_use="This date is still in use.")


@router.get("/{day_id}")
def get_exam_day(day_id: PathId, user: CurrentUser, db: DbSession) -> DayDetails:
    """A date with its papers, and the rooms it uses or could use."""
    return exam_rooms.read_day(db, permissions.get_row(db, user, ExamDay, day_id))


@router.put("/{day_id}/rooms", status_code=status.HTTP_204_NO_CONTENT)
def save_exam_day_rooms(
    day_id: PathId, data: DayRoomsUpdate, user: CurrentUser, db: DbSession
) -> None:
    permissions.get_row(db, user, ExamDay, day_id)
    exam_rooms.save_rooms(db, day_id, data.room_ids)


@router.get("/{day_id}/plan")
def get_plan(day_id: PathId, user: CurrentUser, db: DbSession) -> PlanRead | None:
    """The seat plan without the students, or null if there is none yet."""
    return plans.read_plan(db, permissions.get_row(db, user, ExamDay, day_id))


@router.put("/{day_id}/plan", status_code=status.HTTP_204_NO_CONTENT)
def make_plan(
    day_id: PathId, data: PlanSettings, user: CurrentUser, db: DbSession
) -> None:
    """Make a seat plan. It replaces the earlier one."""
    permissions.get_row(db, user, ExamDay, day_id)
    plans.make_plan(db, day_id, Settings(**data.model_dump()))


@router.delete("/{day_id}/plan", status_code=status.HTTP_204_NO_CONTENT)
def delete_plan(day_id: PathId, user: CurrentUser, db: DbSession) -> None:
    plans.delete_plan(db, permissions.get_row(db, user, ExamDay, day_id))


@router.get("/{day_id}/plan/rooms/{room_id}")
def get_plan_room(
    day_id: PathId, room_id: PathId, user: CurrentUser, db: DbSession
) -> PlanRoomRead:
    """One room of the plan, bench by bench."""
    return plans.read_room(
        db, permissions.get_row(db, user, ExamDay, day_id), room_id
    )
