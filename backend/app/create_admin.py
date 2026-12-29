"""Create a super admin from the Terminal: python -m app.create_admin

Needed for the first account, and useful if every super admin is locked out.
"""

import sys
from getpass import getpass

from pydantic import ValidationError

from app.database import SessionLocal
from app.errors import AppError
from app.models import Role
from app.schemas.accounts import UserCreate
from app.services.users import create_user


def main() -> None:
    email = input("Email: ")
    full_name = input("Full name: ")
    password = getpass("Password (at least 10 characters, not shown): ")
    if password != getpass("Password again: "):
        sys.exit("The passwords are different. Nothing was created.")

    try:
        data = UserCreate(
            email=email,
            full_name=full_name,
            role=Role.SUPER_ADMIN,
            temporary_password=password,
        )
        with SessionLocal() as db:
            create_user(
                db,
                email=data.email,
                full_name=data.full_name,
                role=data.role,
                password=password,
                must_change_password=False,
            )
    except ValidationError as error:
        # Show only the messages, because the full error contains the password.
        problems = [f"{item['loc'][0]}: {item['msg']}" for item in error.errors()]
        sys.exit("\n".join(problems))
    except AppError as error:
        sys.exit(str(error))
    print(f"Super admin {data.email} created. You can log in now.")


if __name__ == "__main__":
    main()
