"""Batch endpoints."""

from fastapi import APIRouter, status

from app.models import Batch, Course
from app.routers.common import CurrentUser, DbSession, FilterId, PathId
from app.schemas.academic import BatchCreate, BatchRead, BatchUpdate
from app.schemas.students import ImportReport, StudentImport
from app.services import academic, crud, permissions, student_import

router = APIRouter(prefix="/batches", tags=["batches"])


@router.get("")
def list_batches(
    user: CurrentUser, db: DbSession, course_id: FilterId = None
) -> list[BatchRead]:
    return permissions.list_rows(
        db, user, Batch, order_by=Batch.intake_year.desc(), course_id=course_id
    )


@router.get("/{batch_id}")
def get_batch(batch_id: PathId, user: CurrentUser, db: DbSession) -> BatchRead:
    return permissions.get_row(db, user, Batch, batch_id)


@router.post("", status_code=status.HTTP_201_CREATED)
def create_batch(data: BatchCreate, user: CurrentUser, db: DbSession) -> BatchRead:
    permissions.get_row(db, user, Course, data.course_id)
    return academic.create_batch(db, data.course_id, data.intake_year)


@router.patch("/{batch_id}")
def update_batch(
    batch_id: PathId, data: BatchUpdate, user: CurrentUser, db: DbSession
) -> BatchRead:
    permissions.get_row(db, user, Batch, batch_id)
    changes = data.model_dump(exclude_unset=True)
    return crud.update_row(db, Batch, batch_id, changes)


@router.delete("/{batch_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_batch(batch_id: PathId, user: CurrentUser, db: DbSession) -> None:
    permissions.get_row(db, user, Batch, batch_id)
    crud.delete_row(
        db,
        Batch,
        batch_id,
        in_use="This batch still has students or exam papers. Remove them first.",
    )


@router.post("/{batch_id}/import-students")
def import_students(
    batch_id: PathId, data: StudentImport, user: CurrentUser, db: DbSession
) -> ImportReport:
    batch = permissions.get_row(db, user, Batch, batch_id)
    return student_import.import_students(db, batch, data.csv_text, save=data.save)
