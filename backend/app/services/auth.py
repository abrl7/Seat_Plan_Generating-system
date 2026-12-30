"""Login, logout and changing your own password."""

from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.errors import BadRequestError, NotLoggedInError
from app.models import LoginSession, User
from app.security import hash_password, hash_token, new_token, password_matches

SESSION_LENGTH = timedelta(hours=8)
MAX_FAILED_LOGINS = 5
LOCK_LENGTH = timedelta(minutes=15)

# The same words whether the email, the password or the account is the problem,
# so nobody can use the login page to find out which emails exist.
LOGIN_FAILED = (
    "Wrong email or password. After 5 wrong passwords, "
    "an account is locked for 15 minutes."
)


def _check_password(db: Session, user: User | None, password: str) -> bool:
    """Check a password and count wrong ones.

    The caller must have locked the user's row, so that many guesses sent at the
    same moment are counted one by one.
    """
    matches = password_matches(password, user.password_hash if user else None)
    if user is None or not user.is_active:
        return False

    now = datetime.now(UTC)
    if user.locked_until and user.locked_until > now:
        return False

    if matches:
        user.failed_logins = 0
        user.locked_until = None
    else:
        user.failed_logins += 1
        if user.failed_logins >= MAX_FAILED_LOGINS:
            user.failed_logins = 0
            user.locked_until = now + LOCK_LENGTH
    return matches


def login(db: Session, email: str, password: str) -> tuple[User, str]:
    """Return the user and a new token for the browser's cookie."""
    user = db.scalar(select(User).where(User.email == email).with_for_update())
    if not _check_password(db, user, password):
        db.commit()  # keeps the count of wrong passwords
        raise NotLoggedInError(LOGIN_FAILED)
    return start_session(db, user)


def start_session(db: Session, user: User) -> tuple[User, str]:
    """Log this user in. The caller must have checked that they may."""
    now = datetime.now(UTC)
    token = new_token()
    db.execute(delete(LoginSession).where(LoginSession.expires_at <= now))
    db.add(
        LoginSession(
            user_id=user.id,
            token_hash=hash_token(token),
            expires_at=now + SESSION_LENGTH,
        )
    )
    db.commit()
    return user, token


def find_user(db: Session, token: str) -> User | None:
    """The user this token belongs to, if the login is still valid."""
    return db.scalar(
        select(User)
        .join(LoginSession, LoginSession.user_id == User.id)
        .where(
            LoginSession.token_hash == hash_token(token),
            LoginSession.expires_at > datetime.now(UTC),
            User.is_active,
        )
    )


def logout(db: Session, token: str) -> None:
    db.execute(delete(LoginSession).where(LoginSession.token_hash == hash_token(token)))
    db.commit()


def change_password(
    db: Session, user: User, token: str, current_password: str, new_password: str
) -> None:
    db.refresh(user, with_for_update=True)
    if not _check_password(db, user, current_password):
        db.commit()
        raise BadRequestError(
            "Your current password is wrong. After 5 wrong passwords, "
            "your account is locked for 15 minutes."
        )
    if new_password == current_password:
        db.rollback()
        raise BadRequestError("Choose a password that is different from the current one.")

    user.password_hash = hash_password(new_password)
    user.must_change_password = False
    # Log out every other browser, in case someone else knew the old password.
    db.execute(
        delete(LoginSession).where(
            LoginSession.user_id == user.id,
            LoginSession.token_hash != hash_token(token),
        )
    )
    db.commit()
