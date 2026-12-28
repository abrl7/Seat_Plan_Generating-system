"""Section endpoints."""

from fastapi import APIRouter, status

from app.models import Batch, Section
from app.routers.common import DbSession, FilterId, PathId
from app.schemas.academic import SectionCreate, SectionRead, SectionUpdate
from app.services import academic, crud

router = APIRouter(prefix="/sections", tags=["sections"])


@router.get("")
def list_sections(db: DbSession, batch_id: FilterId = None) -> list[SectionRead]:
    return crud.list_rows(db, Section, order_by=Section.name, batch_id=batch_id)


@router.get("/{section_id}")
def get_section(section_id: PathId, db: DbSession) -> SectionRead:
    return crud.get_row(db, Section, section_id)


@router.post("", status_code=status.HTTP_201_CREATED)
def create_section(data: SectionCreate, db: DbSession) -> SectionRead:
    crud.get_row(db, Batch, data.batch_id)
    return crud.create_row(db, Section(**data.model_dump()))


@router.patch("/{section_id}")
def update_section(section_id: PathId, data: SectionUpdate, db: DbSession) -> SectionRead:
    changes = data.model_dump(exclude_unset=True)
    return crud.update_row(db, Section, section_id, changes)


@router.delete("/{section_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_section(section_id: PathId, db: DbSession) -> None:
    academic.delete_section(db, section_id)
