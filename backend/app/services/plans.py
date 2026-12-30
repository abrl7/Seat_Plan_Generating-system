"""Making, saving and reading the seat plan of an exam date.

The seating itself is decided in seating.py. This file collects what it needs
from the database and stores the result.
"""

import hashlib
import re
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass

from sqlalchemy import delete, insert, select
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
from app.services import availability, crud, seating, sittings
from app.services.seating import Placement, Rule, Settings


@dataclass
class PlanInput:
    """Everything a plan depends on, apart from its settings."""

    papers: list[seating.Paper]
    rooms: list[seating.Room]
    benches: dict[int, list[dict]]  # of each room, with the broken ones

    def fingerprint(self) -> str:
        papers = sorted((paper.id, list(paper.students)) for paper in self.papers)
        rooms = sorted(
            (room_id, [tuple(bench.values()) for bench in benches])
            for room_id, benches in self.benches.items()
        )
        return hashlib.sha256(repr((papers, rooms)).encode()).hexdigest()


def make_plan(db: Session, day_id: int, settings: Settings) -> None:
    """Make a plan and replace the earlier one."""
    # Papers, rooms and the date can't change until we have finished.
    day = availability.lock_day(db, day_id)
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
    data = _collect(db, day)
    _check_seats(data, settings)
    placements = seating.make_plan(data.rooms, data.papers, settings)

    with crud.saving(db):
        db.execute(delete(SeatPlan).where(SeatPlan.exam_day_id == day.id))
        plan = SeatPlan(
            exam_day_id=day.id, fingerprint=data.fingerprint(), **asdict(settings)
        )
        db.add(plan)
        db.flush()  # sends the INSERT now, which gives plan its id
        db.execute(
            insert(PlanRoom),
            [
                {"plan_id": plan.id, "room_id": room.id, "benches": data.benches[room.id]}
                for room in data.rooms
            ],
        )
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


def delete_plan(db: Session, day: ExamDay) -> None:
    removed = db.execute(delete(SeatPlan).where(SeatPlan.exam_day_id == day.id))
    db.commit()
    if removed.rowcount == 0:
        raise NotFoundError("This date has no seat plan.")


def read_plan(db: Session, day: ExamDay) -> dict | None:
    """The settings, the rooms and the number of problems. None without a plan."""
    plan = db.scalar(select(SeatPlan).where(SeatPlan.exam_day_id == day.id))
    if plan is None:
        return None
    settings = _settings_of(plan)
    placements = _read_placements(db, plan)
    problems = seating.find_problems(placements, settings)
    students_in = Counter(placement.room_id for placement in placements)
    problems_in = defaultdict(list)
    for problem in problems:
        problems_in[problem[0].room_id].append(problem)

    rooms = db.execute(
        select(Room.id, Room.name, Building.code.label("building_code"))
        .join(PlanRoom, PlanRoom.room_id == Room.id)
        .join(Building, Room.building_id == Building.id)
        .where(PlanRoom.plan_id == plan.id)
    ).mappings()
    return {
        "created_at": plan.created_at,
        "is_outdated": _is_outdated(db, day, plan),
        "settings": asdict(settings),
        "problems": _count(problems),
        "rooms": [
            {
                **room,
                "student_count": students_in[room["id"]],
                "problems": _count(problems_in[room["id"]]),
            }
            for room in sorted(rooms, key=_room_order)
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

    placements = _read_placements(db, plan, room_id)
    problems = seating.find_problems(placements, _settings_of(plan))
    broken_rule_of = {}
    for first, second, _, rule in problems:
        for placement in (first, second):
            if broken_rule_of.get(placement.student_id) != Rule.NEVER:
                broken_rule_of[placement.student_id] = rule

    in_room = (SeatAssignment.plan_id == plan.id, SeatAssignment.room_id == room_id)
    students = db.execute(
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
    students_with = Counter(placement.paper_id for placement in placements)
    papers = db.scalars(
        select(Paper).where(Paper.exam_day_id == day.id).order_by(Paper.subject)
    )
    return {
        "id": room.id,
        "name": room.name,
        "building_code": db.get(Building, room.building_id).code,
        "exam_id": exam.id,
        "exam_name": exam.name,
        "held_on": day.held_on,
        "is_outdated": _is_outdated(db, day, plan),
        "student_count": len(placements),
        "problems": _count(problems),
        # Papers without students here stay in the list, so that a paper has the
        # same letter and color in every room.
        "papers": [
            {
                "id": paper.id,
                "subject": paper.subject,
                "code": paper.code,
                "student_count": students_with[paper.id],
            }
            for paper in papers
        ],
        "benches": plan_room.benches,
        "seats": [
            {**student, "broken_rule": broken_rule_of.get(student["student_id"])}
            for student in students
        ],
    }


def _collect(db: Session, day: ExamDay) -> PlanInput:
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
    students = sum(len(paper.students) for paper in data.papers)
    if students == 0:
        raise BadRequestError("Nobody has a paper on this date yet.")
    seats = seating.count_seats(data.rooms, settings.leave_gap)
    if seats >= students:
        return
    message = f"{students} students, but only {seats} seats. Choose more rooms"
    if settings.leave_gap and seating.count_seats(data.rooms, False) >= students:
        message += ", or use every seat of a bench"
    raise BadRequestError(f"{message}.")


def _room_order(room) -> tuple:
    """Building, then room, with room 9 before room 10."""
    parts = re.split(r"([0-9]+)", room["name"])
    # Splitting this way, every second part is a number.
    name = [int(part) if i % 2 else part for i, part in enumerate(parts)]
    return room["building_code"], name, room["id"]


def _settings_of(plan: SeatPlan) -> Settings:
    return Settings(
        fill_order=seating.FillOrder(plan.fill_order),
        side_rule=Rule(plan.side_rule),
        front_rule=Rule(plan.front_rule),
        diagonal_rule=Rule(plan.diagonal_rule),
        leave_gap=plan.leave_gap,
        use_all_rooms=plan.use_all_rooms,
    )


def _is_outdated(db: Session, day: ExamDay, plan: SeatPlan) -> bool:
    return _collect(db, day).fingerprint() != plan.fingerprint


def _read_placements(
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
