"""Add or remove made-up students from the Terminal.

python -m app.manage_test_data create
python -m app.manage_test_data remove
"""

import argparse
import sys

from app.database import SessionLocal
from app.errors import AppError
from app.services.test_data import create_test_data, remove_test_data


def main() -> None:
    parser = argparse.ArgumentParser(description="Made-up students in a Test Faculty.")
    parser.add_argument("action", choices=["create", "remove"])
    action = parser.parse_args().action

    try:
        with SessionLocal() as db:
            if action == "create":
                print(f"Created {create_test_data(db)} students in the Test Faculty.")
            else:
                print(f"Removed the Test Faculty and its {remove_test_data(db)} students.")
    except AppError as error:
        sys.exit(str(error))


if __name__ == "__main__":
    main()
