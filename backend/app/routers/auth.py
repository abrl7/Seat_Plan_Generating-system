"""Login, logout and your own account."""

from fastapi import APIRouter, Response, status

from app.config import settings
from app.routers.common import SESSION_COOKIE, DbSession, LoggedInUser, SessionToken
from app.schemas.accounts import LoginRequest, PasswordChange, UserRead
from app.services import auth, demo

router = APIRouter(prefix="/auth", tags=["auth"])

COOKIE_OPTIONS = {
    "path": "/api",
    "httponly": True,  # JavaScript can't read it, so a bad script can't steal it
    "samesite": "lax",  # other websites can't make changes with it
    "secure": settings.cookie_secure,  # sent only over HTTPS
}


def set_login_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        SESSION_COOKIE,
        token,
        max_age=int(auth.SESSION_LENGTH.total_seconds()),
        **COOKIE_OPTIONS,
    )


@router.post("/login")
def login(data: LoginRequest, response: Response, db: DbSession) -> UserRead:
    user, token = auth.login(db, data.email, data.password)
    set_login_cookie(response, token)
    return user


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(response: Response, db: DbSession, token: SessionToken = None) -> None:
    if token:
        auth.logout(db, token)
    response.delete_cookie(SESSION_COOKIE, **COOKIE_OPTIONS)


@router.get("/me")
def get_me(user: LoggedInUser) -> UserRead:
    return user


@router.post("/password", status_code=status.HTTP_204_NO_CONTENT)
def change_password(
    data: PasswordChange, user: LoggedInUser, db: DbSession, token: SessionToken
) -> None:
    demo.forbid_in_demo()
    auth.change_password(db, user, token, data.current_password, data.new_password)
