"""Admin accounts. Only super admins can use these."""

from fastapi import APIRouter, Depends, status

from app.routers.common import DbSession, PathId, get_super_admin
from app.schemas.accounts import PasswordReset, UserCreate, UserRead, UserUpdate
from app.services import users

router = APIRouter(
    prefix="/users", tags=["users"], dependencies=[Depends(get_super_admin)]
)


@router.get("")
def list_users(db: DbSession) -> list[UserRead]:
    return users.list_users(db)


@router.post("", status_code=status.HTTP_201_CREATED)
def create_user(data: UserCreate, db: DbSession) -> UserRead:
    return users.create_user(
        db,
        email=data.email,
        full_name=data.full_name,
        role=data.role,
        faculty_id=data.faculty_id,
        password=data.temporary_password,
    )


@router.patch("/{user_id}")
def update_user(user_id: PathId, data: UserUpdate, db: DbSession) -> UserRead:
    return users.update_user(db, user_id, data.model_dump(exclude_unset=True))


@router.post("/{user_id}/reset-password")
def reset_password(user_id: PathId, data: PasswordReset, db: DbSession) -> UserRead:
    return users.reset_password(db, user_id, data.temporary_password)
