"""Add or remove made-up students and classrooms from the Terminal.

python -m app.manage_test_data create
python -m app.manage_test_data remove
"""

import argparse
import sys

from app.database import SessionLocal
from app.errors import AppError
from app.services.test_data import create_test_data, remove_test_data


def main() -> None:
    parser = argparse.ArgumentParser(description="Made-up students and rooms.")
    parser.add_argument("action", choices=["create", "remove"])
    action = parser.parse_args().action

    try:
        with SessionLocal() as db:
            if action == "create":
                students, rooms = create_test_data(db)
                print(f"Test Faculty: added {students} students and {rooms} rooms.")
            else:
                students, rooms = remove_test_data(db)
                print(f"Test Faculty: removed {students} students and {rooms} rooms.")
    except AppError as error:
        sys.exit(str(error))


if __name__ == "__main__":
    main()
