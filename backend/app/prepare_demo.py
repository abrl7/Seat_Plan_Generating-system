"""Fill the demo's database before the first visitor: python -m app.prepare_demo"""

import sys

from app.config import settings
from app.database import SessionLocal
from app.services import demo


def main() -> None:
    if not settings.demo_mode:
        sys.exit("DEMO_MODE is not on. Nothing was changed.")
    try:
        with SessionLocal() as db:
            print("New demo data." if demo.prepare(db) else "The demo data is recent.")
    except demo.NotADemoError as error:
        sys.exit(str(error))


if __name__ == "__main__":
    main()
