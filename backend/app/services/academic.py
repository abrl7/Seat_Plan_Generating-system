"""Rules for batches and sections that go beyond plain create and delete."""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.errors import ConflictError, NotFoundError
from app.models import Batch, Course, Section
from app.services import crud

DEFAULT_SECTION = "A"


def create_batch(db: Session, course_id: int, intake_year: int) -> Batch:
    """Create a batch together with Section A.

    Both are saved in one transaction, so a batch never exists without a section.
    """
    crud.get_row(db, Course, course_id)
    batch = Batch(course_id=course_id, intake_year=intake_year)
    with crud.saving(db):
        db.add(batch)
        db.flush()  # sends the INSERT now, which gives batch its id
        db.add(Section(batch_id=batch.id, name=DEFAULT_SECTION))
    return batch


def delete_section(db: Session, section_id: int) -> None:
    section = crud.get_row(db, Section, section_id)

    # Lock the batch until we finish. Otherwise two admins deleting the last two
    # sections at the same moment could leave the batch with none.
    batch_id = section.batch_id
    db.execute(select(Batch.id).where(Batch.id == batch_id).with_for_update())

    count = db.scalar(
        select(func.count()).select_from(Section).where(Section.batch_id == batch_id)
    )
    if count == 0:
        raise NotFoundError("Section not found.")
    if count == 1:
        raise ConflictError("A batch needs at least one section.")
    crud.delete_row(
        db,
        Section,
        section_id,
        in_use="This section still has students. Remove them first.",
    )
