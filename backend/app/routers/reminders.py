"""Seat plans that need an admin's attention soon."""

from fastapi import APIRouter

from app.routers.common import CurrentUser, DbSession
from app.schemas.reminders import Reminder
from app.services import email_timer

router = APIRouter(prefix="/reminders", tags=["reminders"])


@router.get("")
def list_reminders(user: CurrentUser, db: DbSession) -> list[Reminder]:
    return email_timer.list_reminders(db, user)
