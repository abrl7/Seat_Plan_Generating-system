"""Paper endpoints. The routine in exams.py lists them."""

from fastapi import APIRouter, status

from app.models import ExamDay, Paper, Student
from app.routers.common import CurrentUser, DbSession, PathId
from app.schemas.exams import (
    PaperCreate,
    PaperRead,
    PaperStudents,
    PaperUpdate,
    ResitCreate,
)
from app.services import crud, exams, permissions, sittings

router = APIRouter(prefix="/papers", tags=["papers"])


@router.post("", status_code=status.HTTP_201_CREATED)
def create_paper(data: PaperCreate, user: CurrentUser, db: DbSession) -> PaperRead:
    permissions.get_row(db, user, ExamDay, data.exam_day_id)
    values = data.model_dump(exclude={"exam_day_id", "batch_ids"})
    return exams.create_paper(db, data.exam_day_id, values, data.batch_ids)


@router.patch("/{paper_id}")
def update_paper(
    paper_id: PathId, data: PaperUpdate, user: CurrentUser, db: DbSession
) -> PaperRead:
    paper = permissions.get_row(db, user, Paper, paper_id)
    values = data.model_dump(exclude_unset=True)
    batch_ids = values.pop("batch_ids", None)
    return exams.update_paper(db, paper, values, batch_ids)


@router.delete("/{paper_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_paper(paper_id: PathId, user: CurrentUser, db: DbSession) -> None:
    permissions.get_row(db, user, Paper, paper_id)
    crud.delete_row(db, Paper, paper_id, in_use="This paper is still in use.")


@router.get("/{paper_id}/students")
def list_paper_students(
    paper_id: PathId, user: CurrentUser, db: DbSession
) -> PaperStudents:
    """Everyone sitting the paper: resits first, then the batches."""
    return sittings.read_paper(db, permissions.get_row(db, user, Paper, paper_id))


@router.post("/{paper_id}/resits", status_code=status.HTTP_204_NO_CONTENT)
def add_resit(
    paper_id: PathId, data: ResitCreate, user: CurrentUser, db: DbSession
) -> None:
    paper = permissions.get_row(db, user, Paper, paper_id)
    student = permissions.get_row(db, user, Student, data.student_id)
    sittings.add_resit(db, paper, student)


@router.delete(
    "/{paper_id}/resits/{student_id}", status_code=status.HTTP_204_NO_CONTENT
)
def remove_resit(
    paper_id: PathId, student_id: PathId, user: CurrentUser, db: DbSession
) -> None:
    sittings.remove_resit(
        db, permissions.get_row(db, user, Paper, paper_id), student_id
    )
