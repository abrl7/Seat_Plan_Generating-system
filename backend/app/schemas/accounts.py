"""What the API accepts and returns for login and admin accounts."""

from typing import Annotated

from pydantic import AfterValidator, EmailStr, Field

from app.models import Role
from app.schemas.common import Name, ReadModel, RequestModel, RowId

# Lowercase, so Ram@x.com and ram@x.com are the same account.
Email = Annotated[EmailStr, AfterValidator(str.lower)]
# Length matters more than symbols. The upper limit stops anyone from making the
# server hash enormous texts.
NewPassword = Annotated[str, Field(min_length=10, max_length=128)]
TypedPassword = Annotated[str, Field(max_length=128)]


class LoginRequest(RequestModel):
    email: Email
    password: TypedPassword


class PasswordChange(RequestModel):
    current_password: TypedPassword
    new_password: NewPassword


class PasswordReset(RequestModel):
    temporary_password: NewPassword


class UserCreate(RequestModel):
    email: Email
    full_name: Name
    role: Role
    faculty_id: RowId | None = None
    temporary_password: NewPassword


class UserUpdate(RequestModel):
    """None marks "not sent", as in the other Update schemas."""

    email: Email = None
    full_name: Name = None
    role: Role = None
    faculty_id: RowId | None = None
    is_active: bool = None


class UserRead(ReadModel):
    # password_hash is deliberately missing, so it can never leave the server.
    email: str
    full_name: str
    role: Role
    faculty_id: int | None
    is_active: bool
    must_change_password: bool
