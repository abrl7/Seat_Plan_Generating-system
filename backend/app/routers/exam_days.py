"""Exam date endpoints. The routine in exams.py lists them."""

from fastapi import APIRouter, status

from app.models import Exam, ExamDay
from app.routers.common import CurrentUser, DbSession, PathId
from app.schemas.exams import ExamDayCreate, ExamDayRead, ExamDayUpdate
from app.services import crud, exams, permissions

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
