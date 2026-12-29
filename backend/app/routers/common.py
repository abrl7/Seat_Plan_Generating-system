"""Parameter types that the routers share."""

from typing import Annotated

from fastapi import Cookie, Depends, Path, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.errors import ForbiddenError, NotLoggedInError
from app.models import Role, User
from app.schemas.common import MAX_ID
from app.services import auth

DbSession = Annotated[Session, Depends(get_db)]
PathId = Annotated[int, Path(ge=1, le=MAX_ID)]
FilterId = Annotated[int | None, Query(ge=1, le=MAX_ID)]

SESSION_COOKIE = "session"
SessionToken = Annotated[str | None, Cookie(alias=SESSION_COOKIE)]


# Three checks, each stricter than the one before.


def get_logged_in_user(db: DbSession, token: SessionToken = None) -> User:
    user = auth.find_user(db, token) if token else None
    if user is None:
        raise NotLoggedInError("Please log in.")
    return user


# Anyone logged in, even if they still have a temporary password.
LoggedInUser = Annotated[User, Depends(get_logged_in_user)]


def get_current_user(user: LoggedInUser) -> User:
    if user.must_change_password:
        raise ForbiddenError("Change your temporary password first.")
    return user


# The normal choice.
CurrentUser = Annotated[User, Depends(get_current_user)]


def get_super_admin(user: CurrentUser) -> User:
    if user.role != Role.SUPER_ADMIN:
        raise ForbiddenError("Only a super admin can do this.")
    return user
