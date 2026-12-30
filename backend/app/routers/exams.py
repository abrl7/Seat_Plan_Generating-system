"""Exam endpoints."""

from fastapi import APIRouter, status

from app.models import Exam
from app.routers.common import CurrentUser, DbSession, FilterId, PathId
from app.schemas.exams import (
    ExamBatch,
    ExamCreate,
    ExamRead,
    ExamUpdate,
    RoutineDay,
)
from app.services import crud, exams, permissions

router = APIRouter(prefix="/exams", tags=["exams"])


@router.get("")
def list_exams(
    user: CurrentUser, db: DbSession, faculty_id: FilterId = None
) -> list[ExamRead]:
    return permissions.list_rows(
        db, user, Exam, order_by=Exam.id.desc(), faculty_id=faculty_id
    )


@router.get("/{exam_id}")
def get_exam(exam_id: PathId, user: CurrentUser, db: DbSession) -> ExamRead:
    return permissions.get_row(db, user, Exam, exam_id)


@router.post("", status_code=status.HTTP_201_CREATED)
def create_exam(data: ExamCreate, user: CurrentUser, db: DbSession) -> ExamRead:
    return exams.create_exam(db, user, data.model_dump())


@router.patch("/{exam_id}")
def update_exam(
    exam_id: PathId, data: ExamUpdate, user: CurrentUser, db: DbSession
) -> ExamRead:
    permissions.get_row(db, user, Exam, exam_id)
    return crud.update_row(db, Exam, exam_id, data.model_dump(exclude_unset=True))


@router.delete("/{exam_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_exam(exam_id: PathId, user: CurrentUser, db: DbSession) -> None:
    permissions.get_row(db, user, Exam, exam_id)
    crud.delete_row(
        db, Exam, exam_id, in_use="This exam still has dates. Remove them first."
    )


@router.get("/{exam_id}/routine")
def get_routine(exam_id: PathId, user: CurrentUser, db: DbSession) -> list[RoutineDay]:
    return exams.read_routine(db, permissions.get_row(db, user, Exam, exam_id))


@router.get("/{exam_id}/batches")
def list_batches(exam_id: PathId, user: CurrentUser, db: DbSession) -> list[ExamBatch]:
    """The batches that can sit this exam."""
    return exams.list_batches(db, permissions.get_row(db, user, Exam, exam_id))
