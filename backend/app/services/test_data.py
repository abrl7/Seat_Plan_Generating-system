"""Made-up students and classrooms, for trying out the app and the seating engine.

Everything goes into a faculty of its own, so it never mixes with real data and
can be removed again.
"""

import random

from sqlalchemy import Select, delete, func, insert, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.errors import ConflictError, NotFoundError
from app.models import (
    Batch,
    Bench,
    Building,
    Course,
    Department,
    Faculty,
    Room,
    Section,
    Student,
)
from app.services import crud

FACULTY_CODE = "TEST"
ROLL_PREFIX = "TEST-"
DEPARTMENTS = {
    "Test Engineering": ["BCE", "BSE", "BCT"],
    "Test Management": ["BBA", "BBS", "BHM"],
}
YEARS = [2022, 2023, 2024, 2025]
SECTIONS = ["A", "B"]

BUILDING_CODE = "TEST"
# Three kinds of rooms: the number of rows, and the seats of each bench in a row.
# 0 is an aisle.
ROOM_SHAPES = [(7, [3, 3, 0, 3]), (6, [2, 2, 0, 2, 2]), (8, [3, 0, 2, 0, 1])]
ROOM_NAMES = [f"{floor}{number:02}" for floor in (1, 2, 3) for number in range(1, 5)]

FIRST_NAMES = """Aarav Anita Asha Bibek Binod Deepa Dipesh Elina Gita Hari Isha
Kabir Kiran Laxmi Manish Maya Nabin Nisha Pooja Prakash Rajan Rita Roshan Sabina
Sagar Sita Sunil Sushma Umesh Yash""".split()
LAST_NAMES = """Adhikari Basnet Bhandari Chaudhary Dahal Gurung Joshi Karki Khadka
Lama Magar Maharjan Pandey Poudel Rai Rana Sharma Tamang Thapa Yadav""".split()


def create_test_data(db: Session) -> tuple[int, int]:
    """Return how many students and rooms were created.

    Adds only what is missing, so running it again after an update of the app
    doesn't disturb the exams you made with the students.
    """
    faculty_id = db.scalar(select(Faculty.id).where(Faculty.code == FACULTY_CODE))
    student_count = 0
    if faculty_id is None:
        student_count = _create_students(db)
        faculty_id = db.scalar(select(Faculty.id).where(Faculty.code == FACULTY_CODE))
    elif db.scalar(_test_building(faculty_id)):
        raise ConflictError("The test data already exists. Remove it first.")
    return student_count, _create_rooms(db, faculty_id)


def _test_building(faculty_id: int) -> Select:
    return select(Building.id).where(
        Building.faculty_id == faculty_id, Building.code == BUILDING_CODE
    )


def _create_rooms(db: Session, faculty_id: int) -> int:
    with crud.saving(db):
        building = Building(faculty_id=faculty_id, name="Test Block", code=BUILDING_CODE)
        db.add(building)
        db.flush()
        for index, name in enumerate(ROOM_NAMES):
            room = Room(building_id=building.id, name=name, floor=int(name[0]))
            db.add(room)
            db.flush()
            rows, columns = ROOM_SHAPES[index % len(ROOM_SHAPES)]
            db.add_all(
                Bench(
                    room_id=room.id,
                    row_number=row,
                    column_number=column,
                    seats=seats,
                    is_broken=(row, column) == (rows, 1),  # one in each room
                )
                for row in range(1, rows + 1)
                for column, seats in enumerate(columns, start=1)
                if seats
            )
    return len(ROOM_NAMES)


def _create_students(db: Session) -> int:
    # A fixed seed gives the same students every time, so a problem found with
    # this data can be repeated.
    picker = random.Random(1)
    students = []

    with crud.saving(db):
        faculty = Faculty(name="Test Faculty", code=FACULTY_CODE)
        db.add(faculty)
        db.flush()  # sends the INSERT now, which gives faculty its id
        for number, (name, courses) in enumerate(DEPARTMENTS.items(), start=1):
            department = Department(faculty_id=faculty.id, name=name, code=f"T{number}")
            db.add(department)
            db.flush()
            for code in courses:
                course = Course(
                    department_id=department.id, name=f"Test {code}", code=f"TEST-{code}"
                )
                db.add(course)
                db.flush()
                for year in YEARS:
                    students += _create_batch(db, course.id, code, year, picker)
        # One statement for all students, instead of thousands of small ones.
        db.execute(insert(Student), students)
    return len(students)


def _create_batch(
    db: Session, course_id: int, code: str, year: int, picker: random.Random
) -> list[dict]:
    batch = Batch(course_id=course_id, intake_year=year)
    db.add(batch)
    db.flush()

    students = []
    for section_name in SECTIONS:
        section = Section(batch_id=batch.id, name=section_name)
        db.add(section)
        db.flush()
        for _ in range(picker.randint(35, 50)):
            roll_number = f"{ROLL_PREFIX}{year}-{code}-{len(students) + 1:03}"
            has_email = picker.random() > 0.03
            students.append(
                {
                    "section_id": section.id,
                    "roll_number": roll_number,
                    "full_name": f"{picker.choice(FIRST_NAMES)} {picker.choice(LAST_NAMES)}",
                    # example.com is reserved for examples, so no real person can
                    # ever receive these emails.
                    "email": f"{roll_number.lower()}@example.com" if has_email else None,
                    "is_active": picker.random() > 0.02,
                }
            )
    return students


def remove_test_data(db: Session) -> tuple[int, int]:
    """Return how many students and rooms were removed. Removes all or nothing."""
    faculty_id = db.scalar(select(Faculty.id).where(Faculty.code == FACULTY_CODE))
    if faculty_id is None:
        raise NotFoundError("There is no test data.")

    departments = select(Department.id).where(Department.faculty_id == faculty_id)
    courses = select(Course.id).where(Course.department_id.in_(departments))
    batches = select(Batch.id).where(Batch.course_id.in_(courses))
    sections = select(Section.id).where(Section.batch_id.in_(batches))
    # Only students and rooms this command made. If someone added others, RESTRICT stops us
    # below, and nothing is deleted.
    test_students = (
        Student.section_id.in_(sections),
        Student.roll_number.startswith(ROLL_PREFIX),
    )
    test_rooms = (
        Room.building_id.in_(_test_building(faculty_id)),
        Room.name.in_(ROOM_NAMES),
    )
    student_count, room_count = (
        db.scalar(select(func.count()).select_from(model).where(*filters))
        for model, filters in ((Student, test_students), (Room, test_rooms))
    )
    try:
        # From the bottom up. Deleting a batch also deletes its sections.
        db.execute(delete(Student).where(*test_students))
        db.execute(delete(Batch).where(Batch.id.in_(batches)))
        db.execute(delete(Course).where(Course.id.in_(courses)))
        db.execute(delete(Department).where(Department.faculty_id == faculty_id))
        db.execute(delete(Room).where(*test_rooms))
        db.execute(delete(Building).where(Building.id.in_(_test_building(faculty_id))))
        db.execute(delete(Faculty).where(Faculty.id == faculty_id))
        db.commit()
    except IntegrityError as error:
        db.rollback()
        raise ConflictError(
            "The Test Faculty also has students, rooms, exams or admins that you added. "
            "Move or delete those first. Nothing was removed."
        ) from error
    return student_count, room_count
