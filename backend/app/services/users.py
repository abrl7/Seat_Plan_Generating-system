"""Rules for creating and changing admin accounts."""

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.errors import BadRequestError, ConflictError
from app.models import Faculty, LoginSession, Role, User
from app.security import hash_password
from app.services import crud


def _check_faculty(db: Session, role: Role, faculty_id: int | None) -> None:
    if role == Role.SUPER_ADMIN and faculty_id is not None:
        raise BadRequestError("A super admin doesn't belong to a faculty.")
    if role == Role.FACULTY_ADMIN:
        if faculty_id is None:
            raise BadRequestError("Choose a faculty for this admin.")
        crud.get_row(db, Faculty, faculty_id)


def list_users(db: Session) -> list[User]:
    return list(db.scalars(select(User).order_by(User.full_name, User.id)))


def create_user(
    db: Session,
    *,
    email: str,
    full_name: str,
    role: Role,
    password: str,
    faculty_id: int | None = None,
    must_change_password: bool = True,
) -> User:
    _check_faculty(db, role, faculty_id)
    user = User(
        email=email,
        full_name=full_name,
        role=role,
        faculty_id=faculty_id,
        password_hash=hash_password(password),
        must_change_password=must_change_password,
    )
    return crud.create_row(db, user)


def update_user(db: Session, user_id: int, changes: dict) -> User:
    # Lock all active super admins until we finish. Otherwise two of them could
    # deactivate each other at the same moment and lock everyone out.
    active_super_admins = db.scalars(
        select(User.id)
        .where(User.role == Role.SUPER_ADMIN, User.is_active)
        .order_by(User.id)
        .with_for_update()
    ).all()
    user = crud.get_row(db, User, user_id)

    role = changes.get("role", user.role)
    is_active = changes.get("is_active", user.is_active)
    if role == Role.SUPER_ADMIN:
        # Someone promoted to super admin leaves their faculty.
        changes = {"faculty_id": None} | changes
    _check_faculty(db, role, changes.get("faculty_id", user.faculty_id))

    stays_super_admin = role == Role.SUPER_ADMIN and is_active
    if list(active_super_admins) == [user_id] and not stays_super_admin:
        raise ConflictError("There must be at least one active super admin.")

    if not is_active:
        db.execute(delete(LoginSession).where(LoginSession.user_id == user_id))
    return crud.update_row(db, User, user_id, changes)


def reset_password(db: Session, user_id: int, temporary_password: str) -> User:
    """Set a password that must be changed at the next login."""
    user = crud.get_row(db, User, user_id)
    user.password_hash = hash_password(temporary_password)
    user.must_change_password = True
    user.failed_logins = 0
    user.locked_until = None
    db.execute(delete(LoginSession).where(LoginSession.user_id == user_id))
    db.commit()
    return user
