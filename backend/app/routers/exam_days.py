"""Exam date endpoints. The routine in exams.py lists them."""

from typing import Annotated

from fastapi import APIRouter, Query, Response, status

from app.models import Exam, ExamDay
from app.routers.common import CurrentUser, DbSession, PathId
from app.schemas.emails import EmailsQueued, EmailStatus, EmailTimeUpdate
from app.schemas.exams import (
    DayDetails,
    DayRoomsUpdate,
    ExamDayCreate,
    ExamDayRead,
    ExamDayUpdate,
)
from app.schemas.plans import (
    MoveResult,
    PlanPrint,
    PlanRead,
    PlanRoomRead,
    PlanSettings,
    PlanVersion,
    SeatChoice,
    SeatSearch,
)
from app.services import (
    crud,
    email_timer,
    emails,
    exam_rooms,
    exams,
    permissions,
    plan_changes,
    plan_export,
    plans,
)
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
    exams.delete_day(db, day_id)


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
    permissions.get_row(db, user, ExamDay, day_id)
    plans.delete_plan(db, day_id)


@router.get("/{day_id}/plan/rooms/{room_id}")
def get_plan_room(
    day_id: PathId, room_id: PathId, user: CurrentUser, db: DbSession
) -> PlanRoomRead:
    """One room of the plan, bench by bench."""
    return plans.read_room(
        db, permissions.get_row(db, user, ExamDay, day_id), room_id
    )


@router.get("/{day_id}/plan/students")
def find_plan_students(
    day_id: PathId,
    user: CurrentUser,
    db: DbSession,
    search: Annotated[str, Query(min_length=1, max_length=100)],
) -> SeatSearch:
    """Where students sit. Searches roll numbers and names."""
    return plans.find_students(
        db, permissions.get_row(db, user, ExamDay, day_id), search
    )


@router.put("/{day_id}/plan/students/{student_id}")
def move_student(
    day_id: PathId,
    student_id: PathId,
    data: SeatChoice,
    user: CurrentUser,
    db: DbSession,
) -> MoveResult:
    """Move a student to another seat, or swap with the one who sits there."""
    permissions.get_row(db, user, ExamDay, day_id)
    return plan_changes.move_student(db, day_id, student_id, data)


@router.post("/{day_id}/plan/update", status_code=status.HTTP_204_NO_CONTENT)
def update_plan(
    day_id: PathId, data: PlanVersion, user: CurrentUser, db: DbSession
) -> None:
    """Seat new students and remove those who left. Nobody else moves."""
    permissions.get_row(db, user, ExamDay, day_id)
    plan_changes.update_students(db, day_id, data.version)


@router.post("/{day_id}/plan/publish", status_code=status.HTTP_204_NO_CONTENT)
def publish_plan(
    day_id: PathId, data: PlanVersion, user: CurrentUser, db: DbSession
) -> None:
    """Lock the plan, together with the papers and rooms of its date."""
    permissions.get_row(db, user, ExamDay, day_id)
    plan_changes.publish(db, day_id, data.version)


@router.post("/{day_id}/plan/unpublish", status_code=status.HTTP_204_NO_CONTENT)
def unpublish_plan(day_id: PathId, user: CurrentUser, db: DbSession) -> None:
    permissions.get_row(db, user, ExamDay, day_id)
    plan_changes.unpublish(db, day_id)


@router.get("/{day_id}/plan/print")
def get_plan_for_printing(
    day_id: PathId, user: CurrentUser, db: DbSession
) -> PlanPrint:
    """All rooms of a published plan at once."""
    return plan_export.read_published(
        db, permissions.get_row(db, user, ExamDay, day_id)
    )


@router.get("/{day_id}/plan/excel", response_class=Response)
def get_plan_as_excel(day_id: PathId, user: CurrentUser, db: DbSession) -> Response:
    """A published plan as an .xlsx file."""
    day = permissions.get_row(db, user, ExamDay, day_id)
    return Response(
        plan_export.make_workbook(plan_export.read_published(db, day)),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={
            "Content-Disposition": f'attachment; filename="seat-plan-{day.held_on}.xlsx"'
        },
    )


@router.get("/{day_id}/emails")
def get_email_status(day_id: PathId, user: CurrentUser, db: DbSession) -> EmailStatus:
    """Who was told their seat by email, and who wasn't."""
    day = permissions.get_row(db, user, ExamDay, day_id)
    return {**emails.read_status(db, day), **email_timer.read_time(db, day)}


@router.put("/{day_id}/email-time", status_code=status.HTTP_204_NO_CONTENT)
def choose_email_time(
    day_id: PathId, data: EmailTimeUpdate, user: CurrentUser, db: DbSession
) -> None:
    """When the worker sends the emails of this date by itself."""
    permissions.get_row(db, user, ExamDay, day_id)
    email_timer.choose_time(db, day_id, data.send_at)


@router.post("/{day_id}/emails", status_code=status.HTTP_202_ACCEPTED)
def send_emails(day_id: PathId, user: CurrentUser, db: DbSession) -> EmailsQueued:
    """Write to every student who doesn't have a correct email yet.

    202 means "accepted": the worker sends them after this request has ended.
    """
    permissions.get_row(db, user, ExamDay, day_id)
    return EmailsQueued(queued=emails.queue_emails(db, day_id))
