"""Section endpoints."""

from fastapi import APIRouter, status

from app.models import Batch, Section
from app.routers.common import CurrentUser, DbSession, FilterId, PathId
from app.schemas.academic import SectionCreate, SectionRead, SectionUpdate
from app.services import academic, crud, permissions

router = APIRouter(prefix="/sections", tags=["sections"])


@router.get("")
def list_sections(
    user: CurrentUser, db: DbSession, batch_id: FilterId = None
) -> list[SectionRead]:
    return permissions.list_rows(
        db, user, Section, order_by=Section.name, batch_id=batch_id
    )


@router.get("/{section_id}")
def get_section(section_id: PathId, user: CurrentUser, db: DbSession) -> SectionRead:
    return permissions.get_row(db, user, Section, section_id)


@router.post("", status_code=status.HTTP_201_CREATED)
def create_section(
    data: SectionCreate, user: CurrentUser, db: DbSession
) -> SectionRead:
    permissions.get_row(db, user, Batch, data.batch_id)
    return crud.create_row(db, Section(**data.model_dump()))


@router.patch("/{section_id}")
def update_section(
    section_id: PathId, data: SectionUpdate, user: CurrentUser, db: DbSession
) -> SectionRead:
    permissions.get_row(db, user, Section, section_id)
    changes = data.model_dump(exclude_unset=True)
    return crud.update_row(db, Section, section_id, changes)


@router.delete("/{section_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_section(section_id: PathId, user: CurrentUser, db: DbSession) -> None:
    permissions.get_row(db, user, Section, section_id)
    academic.delete_section(db, section_id)
