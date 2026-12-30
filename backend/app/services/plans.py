"""Making, saving and reading the seat plan of an exam date.

The seating itself is decided in seating.py. This file collects what it needs
from the database and stores the result.
"""

import hashlib
import re
from collections import Counter, defaultdict
from collections.abc import Collection
from dataclasses import asdict, dataclass

from sqlalchemy import delete, func, insert, select
from sqlalchemy.orm import Session

from app.errors import BadRequestError, ConflictError, NotFoundError
from app.models import (
    Bench,
    Building,
    Exam,
    ExamDay,
    ExamDayRoom,
    Paper,
    PlanRoom,
    Room,
    SeatAssignment,
    SeatPlan,
    Student,
)
from app.services import availability, crud, layouts, seating, sittings, students
from app.services.seating import Placement, Rule, Settings


@dataclass
class PlanInput:
    """Everything a plan depends on, apart from its settings."""

    papers: list[seating.Paper]
    rooms: list[seating.Room]
    benches: dict[int, list[dict]]  # of each room, with the broken ones

    def paper_of_student(self) -> dict[int, int]:
        """Everyone who needs a seat, in the order of the lists."""
        return {
            student_id: paper.id for paper in self.papers for student_id in paper.students
        }

    def fingerprint(self) -> str:
        papers = sorted((paper.id, list(paper.students)) for paper in self.papers)
        rooms = sorted(
            (room_id, [tuple(bench.values()) for bench in benches])
            for room_id, benches in self.benches.items()
        )
        return hashlib.sha256(repr((papers, rooms)).encode()).hexdigest()


SEARCH_LIMIT = 20  # enough to see that the search must be more exact


def make_plan(db: Session, day_id: int, settings: Settings) -> None:
    """Make a plan and replace the earlier one."""
    # Papers, rooms and the date can't change until we have finished.
    day = availability.lock_draft_day(db, day_id)
    check_clashes(db, day)
    data = collect(db, day)
    _check_seats(data, settings)
    placements = seating.make_plan(data.rooms, data.papers, settings)

    with crud.saving(db):
        db.execute(delete(SeatPlan).where(SeatPlan.exam_day_id == day.id))
        plan = SeatPlan(
            exam_day_id=day.id, fingerprint=data.fingerprint(), **asdict(settings)
        )
        db.add(plan)
        db.flush()  # sends the INSERT now, which gives plan its id
        insert_rooms(db, plan, data, data.benches)
        insert_placements(db, plan, placements)


def check_clashes(db: Session, day: ExamDay) -> None:
    clashes = [
        clash
        for clash in sittings.find_clashes(db, [day.held_on])
        if day.exam_id in clash["exam_ids"]
    ]
    if clashes:
        raise ConflictError(
            f"{clashes[0]['roll_number']} has more than one paper on this date. "
            "Solve all clashes first."
        )


def insert_rooms(
    db: Session, plan: SeatPlan, data: PlanInput, room_ids: Collection[int]
) -> None:
    if room_ids:
        db.execute(
            insert(PlanRoom),
            [
                {"plan_id": plan.id, "room_id": room_id, "benches": data.benches[room_id]}
                for room_id in room_ids
            ],
        )


def insert_placements(
    db: Session, plan: SeatPlan, placements: list[Placement]
) -> None:
    if placements:
        db.execute(
            insert(SeatAssignment),
            [
                {
                    "plan_id": plan.id,
                    "student_id": placement.student_id,
                    "room_id": placement.room_id,
                    "row_number": placement.seat.row,
                    "column_number": placement.seat.column,
                    "seat_number": placement.seat.number,
                    "paper_id": placement.paper_id,
                }
                for placement in placements
            ],
        )


def delete_plan(db: Session, day_id: int) -> None:
    availability.lock_draft_day(db, day_id)
    removed = db.execute(delete(SeatPlan).where(SeatPlan.exam_day_id == day_id))
    db.commit()
    if removed.rowcount == 0:
        raise NotFoundError("This date has no seat plan.")


def read_plan(db: Session, day: ExamDay) -> dict | None:
    """The settings, the problems, and a small map of each room. None without a plan."""
    plan = db.scalar(select(SeatPlan).where(SeatPlan.exam_day_id == day.id))
    if plan is None:
        return None
    settings = settings_of(plan)
    placements = read_placements(db, plan)
    problems = seating.find_problems(placements, settings)
    seats_in = defaultdict(list)
    for placement in placements:
        seats_in[placement.room_id].append(
            {
                "row_number": placement.seat.row,
                "column_number": placement.seat.column,
                "seat_number": placement.seat.number,
                "paper_id": placement.paper_id,
            }
        )
    benches_in = dict(
        db.execute(
            select(PlanRoom.room_id, PlanRoom.benches).where(PlanRoom.plan_id == plan.id)
        ).all()
    )
    problems_in = defaultdict(list)
    for problem in problems:
        problems_in[problem[0].room_id].append(problem)

    data = collect(db, day)
    paper_of = data.paper_of_student()
    seated = {placement.student_id: placement.paper_id for placement in placements}
    moved = select(func.count()).where(
        SeatAssignment.plan_id == plan.id, SeatAssignment.is_moved
    )
    return {
        "created_at": plan.created_at,
        "version": plan.version,
        "published_at": plan.published_at,
        "is_outdated": data.fingerprint() != plan.fingerprint,
        "to_seat": len(paper_of.items() - seated.items()),
        "to_remove": len(seated.keys() - paper_of.keys()),
        "moved_count": db.scalar(moved),
        "settings": asdict(settings),
        "problems": _count(problems),
        "papers": _list_papers(db, day, placements),
        "rooms": [
            {
                **room,
                "student_count": len(seats_in[room["id"]]),
                "problems": _count(problems_in[room["id"]]),
                "benches": benches_in[room["id"]],
                "seats": seats_in[room["id"]],
            }
            for room in list_rooms(db, plan)
        ],
    }


def read_room(db: Session, day: ExamDay, room_id: int) -> dict:
    """Every bench of one room, and who sits there."""
    plan = db.scalar(select(SeatPlan).where(SeatPlan.exam_day_id == day.id))
    plan_room = plan and db.get(PlanRoom, (plan.id, room_id))
    if plan_room is None:
        raise NotFoundError("This room is not in the seat plan.")
    room = db.get(Room, room_id)
    exam = db.get(Exam, day.exam_id)

    placements = read_placements(db, plan, room_id)
    problems = seating.find_problems(placements, settings_of(plan))
    broken_rule_of = {}
    for first, second, _, rule in problems:
        for placement in (first, second):
            if broken_rule_of.get(placement.student_id) != Rule.NEVER:
                broken_rule_of[placement.student_id] = rule

    in_room = (SeatAssignment.plan_id == plan.id, SeatAssignment.room_id == room_id)
    used_room_ids = set(
        db.scalars(
            select(SeatAssignment.room_id)
            .where(SeatAssignment.plan_id == plan.id)
            .distinct()
        )
    )
    seats = db.execute(
        select(
            SeatAssignment.row_number,
            SeatAssignment.column_number,
            SeatAssignment.seat_number,
            SeatAssignment.paper_id,
            SeatAssignment.student_id,
            Student.roll_number,
            Student.full_name,
        )
        .join(Student, SeatAssignment.student_id == Student.id)
        .where(*in_room)
        .order_by(Student.roll_number)
    ).mappings()
    return {
        "id": room.id,
        "name": room.name,
        "building_code": db.get(Building, room.building_id).code,
        "exam_id": exam.id,
        "exam_name": exam.name,
        "held_on": day.held_on,
        "version": plan.version,
        "is_published": plan.published_at is not None,
        "is_outdated": is_outdated(db, day, plan),
        "rooms": [
            {**other, "is_empty": other["id"] not in used_room_ids}
            for other in list_rooms(db, plan)
        ],
        "student_count": len(placements),
        "problems": _count(problems),
        "papers": _list_papers(db, day, placements),
        "benches": plan_room.benches,
        "seats": [
            {**student, "broken_rule": broken_rule_of.get(student["student_id"])}
            for student in seats
        ],
    }


def _list_papers(db: Session, day: ExamDay, placements: list[Placement]) -> list[dict]:
    """All papers of the date, and how many of these students sit each one.

    Papers without students stay in the list, so that a paper has the same letter and
    color on every page.
    """
    students_with = Counter(placement.paper_id for placement in placements)
    papers = db.scalars(
        select(Paper).where(Paper.exam_day_id == day.id).order_by(Paper.subject)
    )
    return [
        {
            "id": paper.id,
            "subject": paper.subject,
            "code": paper.code,
            "student_count": students_with[paper.id],
        }
        for paper in papers
    ]


def find_students(db: Session, day: ExamDay, search: str) -> dict:
    """Where the students matching a search sit."""
    filters = [SeatPlan.exam_day_id == day.id, *students.matching(search)]
    query = (
        select(
            Student.id.label("student_id"),
            Student.roll_number,
            Student.full_name,
            Paper.subject,
            Room.id.label("room_id"),
            Room.name.label("room_name"),
            Building.code.label("building_code"),
            SeatAssignment.row_number,
            SeatAssignment.column_number,
            SeatAssignment.seat_number,
            PlanRoom.benches,
        )
        .select_from(SeatAssignment)
        .join(SeatPlan, SeatAssignment.plan_id == SeatPlan.id)
        .join(
            PlanRoom,
            (PlanRoom.plan_id == SeatAssignment.plan_id)
            & (PlanRoom.room_id == SeatAssignment.room_id),
        )
        .join(Room, SeatAssignment.room_id == Room.id)
        .join(Building, Room.building_id == Building.id)
        .join(Student, SeatAssignment.student_id == Student.id)
        .join(Paper, SeatAssignment.paper_id == Paper.id)
        .where(*filters)
    )
    total = db.scalar(select(func.count()).select_from(query.subquery()))
    rows = db.execute(query.order_by(Student.roll_number).limit(SEARCH_LIMIT))
    return {
        "total": total,
        "items": [
            {
                **row,
                "bench": layouts.label_benches(row["benches"])[
                    row["row_number"], row["column_number"]
                ],
            }
            for row in rows.mappings()
        ],
    }


def is_outdated(db: Session, day: ExamDay, plan: SeatPlan) -> bool:
    return collect(db, day).fingerprint() != plan.fingerprint


def list_rooms(db: Session, plan: SeatPlan) -> list[dict]:
    rooms = db.execute(
        select(
            Room.id,
            Room.name,
            Room.floor,
            Building.code.label("building_code"),
            Building.name.label("building_name"),
        )
        .join(PlanRoom, PlanRoom.room_id == Room.id)
        .join(Building, Room.building_id == Building.id)
        .where(PlanRoom.plan_id == plan.id)
    ).mappings()
    return [dict(room) for room in sorted(rooms, key=_room_order)]


def collect(db: Session, day: ExamDay) -> PlanInput:
    papers = db.scalars(
        select(Paper).where(Paper.exam_day_id == day.id).order_by(Paper.id)
    )
    rooms = db.execute(
        select(Room.id, Room.name, Building.code.label("building_code"))
        .join(ExamDayRoom, ExamDayRoom.room_id == Room.id)
        .join(Building, Room.building_id == Building.id)
        .where(ExamDayRoom.exam_day_id == day.id)
    ).mappings()
    benches = {room["id"]: [] for room in sorted(rooms, key=_room_order)}
    for bench in db.scalars(
        select(Bench)
        .where(Bench.room_id.in_(benches))
        .order_by(Bench.row_number, Bench.column_number)
    ):
        benches[bench.room_id].append(
            {
                "row_number": bench.row_number,
                "column_number": bench.column_number,
                "seats": bench.seats,
                "is_broken": bench.is_broken,
            }
        )
    return PlanInput(
        papers=[
            seating.Paper(paper.id, sittings.list_in_seat_order(db, paper))
            for paper in papers
        ],
        rooms=[
            seating.Room(
                room_id,
                [
                    seating.Bench(b["row_number"], b["column_number"], b["seats"])
                    for b in room_benches
                    if not b["is_broken"]
                ],
            )
            for room_id, room_benches in benches.items()
        ],
        benches=benches,
    )


def _check_seats(data: PlanInput, settings: Settings) -> None:
    needed = sum(len(paper.students) for paper in data.papers)
    if needed == 0:
        raise BadRequestError("Nobody has a paper on this date yet.")
    seats = seating.count_seats(data.rooms, settings.leave_gap)
    if seats >= needed:
        return
    message = f"{needed} students, but only {seats} seats. Choose more rooms"
    if settings.leave_gap and seating.count_seats(data.rooms, False) >= needed:
        message += ", or use every seat of a bench"
    raise BadRequestError(f"{message}.")


def _room_order(room) -> tuple:
    """Building, then room, with room 9 before room 10."""
    parts = re.split(r"([0-9]+)", room["name"])
    # Splitting this way, every second part is a number.
    name = [int(part) if i % 2 else part for i, part in enumerate(parts)]
    return room["building_code"], name, room["id"]


def settings_of(plan: SeatPlan) -> Settings:
    return Settings(
        fill_order=seating.FillOrder(plan.fill_order),
        side_rule=Rule(plan.side_rule),
        front_rule=Rule(plan.front_rule),
        diagonal_rule=Rule(plan.diagonal_rule),
        leave_gap=plan.leave_gap,
        use_all_rooms=plan.use_all_rooms,
    )


def read_placements(
    db: Session, plan: SeatPlan, room_id: int | None = None
) -> list[Placement]:
    """The stored seats, in the form that seating.py works with."""
    rooms = select(PlanRoom).where(PlanRoom.plan_id == plan.id)
    query = select(SeatAssignment).where(SeatAssignment.plan_id == plan.id)
    if room_id is not None:
        rooms = rooms.where(PlanRoom.room_id == room_id)
        query = query.where(SeatAssignment.room_id == room_id)
    bench_seats = {
        (room.room_id, bench["row_number"], bench["column_number"]): bench["seats"]
        for room in db.scalars(rooms)
        for bench in room.benches
    }
    placements = []
    for row in db.scalars(query):
        bench = (row.room_id, row.row_number, row.column_number)
        seat = seating.make_seat(
            row.row_number, row.column_number, row.seat_number, bench_seats[bench]
        )
        placements.append(Placement(row.room_id, seat, row.paper_id, row.student_id))
    return placements


def _count(problems: list[tuple]) -> dict[str, int]:
    counts = seating.count_problems(problems)
    return {"never": counts[Rule.NEVER], "avoid": counts[Rule.AVOID]}
