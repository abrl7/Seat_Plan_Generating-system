"""The seating engine: decides who sits where.

It knows nothing about the database or the website. It gets rooms, papers and
settings, and returns seats. The same input always gives the same plan.

It works in four steps:
1. Decide how many rooms to use, and how many students go into each.
2. Give every room the same mix of papers.
3. In each room, go from seat to seat and choose a paper for each (greedy). Then
   swap seats while that breaks fewer rules (repair).
4. Hand out the seats of each paper in the order of its student list.
"""

from collections import Counter, defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum


class FillOrder(StrEnum):
    COLUMN = "column"
    ROW = "row"
    ZIGZAG = "zigzag"
    BLOCK = "block"


class Rule(StrEnum):
    """What to do about two neighbours with the same paper."""

    NEVER = "never"  # broken only if a student would otherwise have no seat
    AVOID = "avoid"
    ALLOW = "allow"


class Direction(StrEnum):
    SIDE = "side"
    FRONT = "front"
    DIAGONAL = "diagonal"


@dataclass(frozen=True)
class Settings:
    fill_order: FillOrder = FillOrder.COLUMN
    side_rule: Rule = Rule.NEVER
    front_rule: Rule = Rule.AVOID
    diagonal_rule: Rule = Rule.ALLOW
    leave_gap: bool = False
    use_all_rooms: bool = False

    def rule(self, direction: Direction) -> Rule:
        return {
            Direction.SIDE: self.side_rule,
            Direction.FRONT: self.front_rule,
            Direction.DIAGONAL: self.diagonal_rule,
        }[direction]


@dataclass(frozen=True)
class Bench:
    row: int
    column: int
    seats: int


@dataclass(frozen=True)
class Seat:
    row: int
    column: int
    number: int  # counted from the left of the bench
    # Where the seat is from left to right. Every bench is BENCH_WIDTH wide, so
    # benches with different numbers of seats can be compared.
    left: int
    right: int


@dataclass(frozen=True)
class Room:
    id: int
    benches: Sequence[Bench]  # without the broken ones


@dataclass(frozen=True)
class Paper:
    id: int
    students: Sequence[int]  # in the order in which they get their seats


@dataclass(frozen=True)
class Placement:
    room_id: int
    seat: Seat
    paper_id: int
    student_id: int


BENCH_WIDTH = 60  # can be divided by every number of seats from 1 to 6
# One broken "never" must count for more than any number of broken "avoid"s.
WEIGHTS = {Rule.NEVER: 100_000, Rule.AVOID: 1, Rule.ALLOW: 0}
# Limits the repair of one room. It counts tries instead of seconds, so that a
# slower computer still makes the same plan.
MAX_TRIES = 200_000


# --- Seats and neighbours ---


def make_seat(row: int, column: int, number: int, seats: int) -> Seat:
    width = BENCH_WIDTH // seats
    left = column * BENCH_WIDTH + (number - 1) * width
    return Seat(row, column, number, left, left + width)


def usable_seats(room: Room, leave_gap: bool) -> list[Seat]:
    """From front to back, and from left to right."""
    seats = [
        make_seat(bench.row, bench.column, number, bench.seats)
        for bench in sorted(room.benches, key=lambda bench: (bench.row, bench.column))
        for number in range(1, bench.seats + 1)
    ]
    if not leave_gap:
        return seats
    # Take a seat unless its left neighbour was taken. This also leaves a gap
    # between two benches that stand side by side.
    taken = []
    for seat in seats:
        if not (taken and taken[-1].row == seat.row and taken[-1].right == seat.left):
            taken.append(seat)
    return taken


def find_neighbours(seats: Sequence[Seat]) -> list[tuple[int, int, Direction]]:
    """Every pair of neighbours, as positions in the given list.

    Students on both sides of an aisle, a gap or a broken bench are not neighbours.
    """
    by_bench = defaultdict(list)
    for index, seat in enumerate(seats):
        by_bench[seat.row, seat.column].append(index)

    pairs = []
    for first, a in enumerate(seats):
        for column in (a.column, a.column + 1):
            for second in by_bench[a.row, column]:
                if seats[second].left == a.right:
                    pairs.append((first, second, Direction.SIDE))
        for column in (a.column - 1, a.column, a.column + 1):
            for second in by_bench[a.row + 1, column]:
                b = seats[second]
                if a.left < b.right and b.left < a.right:
                    pairs.append((first, second, Direction.FRONT))
                elif a.left == b.right or b.left == a.right:
                    pairs.append((first, second, Direction.DIAGONAL))
    return pairs


def sort_seats(seats: Sequence[Seat], fill_order: FillOrder) -> list[Seat]:
    if fill_order == FillOrder.COLUMN:
        return sorted(seats, key=lambda seat: (seat.left, seat.row))
    if fill_order == FillOrder.ROW:
        return sorted(seats, key=lambda seat: (seat.row, seat.left))
    if fill_order == FillOrder.ZIGZAG:  # every second row from right to left
        return sorted(
            seats,
            key=lambda seat: (seat.row, seat.left if seat.row % 2 else -seat.left),
        )
    # Block by block: the benches between two aisles, row by row.
    columns = {seat.column for seat in seats}
    block_of, block = {}, 0
    for column in sorted(columns):
        if column - 1 not in columns:
            block += 1
        block_of[column] = block
    return sorted(seats, key=lambda seat: (block_of[seat.column], seat.row, seat.left))


# --- Sharing out students ---


def share_out(total: int, sizes: Sequence[int]) -> list[int]:
    """Split a total in proportion to the sizes, without losing anyone to rounding.

    share_out(10, [50, 25, 25]) -> [5, 3, 2]
    """
    whole = sum(sizes)
    if whole == 0:
        return [0] * len(sizes)
    shares = [total * size // whole for size in sizes]
    # Those who lost most by rounding down get the students left over.
    by_loss = sorted(
        range(len(sizes)), key=lambda i: -(total * sizes[i] % whole)
    )
    for index in by_loss[: total - sum(shares)]:
        shares[index] += 1
    return shares


# --- One room ---


def choose_papers(
    seats: Sequence[Seat], counts: Sequence[int], settings: Settings
) -> list[int | None]:
    """Choose a paper for each seat, or None to leave it empty.

    counts says how many students of each paper must sit here.
    """
    weight_of = defaultdict(int)
    for first, second, direction in find_neighbours(seats):
        weight = WEIGHTS[settings.rule(direction)]
        if weight:
            weight_of[first, second] = weight
    neighbours = [[] for _ in seats]
    for (first, second), weight in weight_of.items():
        neighbours[first].append((second, weight))
        neighbours[second].append((first, weight))

    chosen = _fill(neighbours, counts)
    _repair(neighbours, chosen)
    return chosen


def _fill(neighbours: list[list], counts: Sequence[int]) -> list[int | None]:
    """Greedy: at each seat, take what is best right now.

    That is the paper that breaks the least. If several are equal, it is the one
    with most students still waiting, so that no paper is left over at the end.
    """
    waiting = list(counts)
    empty = len(neighbours) - sum(counts)
    chosen = [None] * len(neighbours)
    for index, nearby in enumerate(neighbours):
        cost = [0] * len(waiting)
        for other, weight in nearby:
            if chosen[other] is not None:
                cost[chosen[other]] += weight
        options = [paper for paper, count in enumerate(waiting) if count]
        if not options:
            break
        best = min(options, key=lambda paper: (cost[paper], -waiting[paper]))
        if cost[best] and empty:
            empty -= 1
        else:
            chosen[index] = best
            waiting[best] -= 1
    return chosen


def _repair(neighbours: list[list], chosen: list[int | None]) -> None:
    """Swap the papers of two seats as long as that breaks fewer rules."""

    def cost(index: int, paper: int | None, ignore: int = -1) -> int:
        if paper is None:
            return 0
        return sum(
            weight
            for other, weight in neighbours[index]
            if chosen[other] == paper and other != ignore
        )

    tries = 0
    improved = True
    while improved and tries < MAX_TRIES:
        improved = False
        for a in range(len(chosen)):
            cost_a = cost(a, chosen[a])
            if cost_a == 0:
                continue
            best_gain, best_b = 0, None
            for b in range(len(chosen)):
                if chosen[a] == chosen[b]:
                    continue
                tries += 1
                before = cost_a + cost(b, chosen[b])
                after = cost(a, chosen[b], ignore=b) + cost(b, chosen[a], ignore=a)
                if before - after > best_gain:
                    best_gain, best_b = before - after, b
            if best_b is not None:
                chosen[a], chosen[best_b] = chosen[best_b], chosen[a]
                improved = True


# --- The whole plan ---


def count_seats(rooms: Sequence[Room], leave_gap: bool) -> int:
    return sum(len(usable_seats(room, leave_gap)) for room in rooms)


def make_plan(
    rooms: Sequence[Room], papers: Sequence[Paper], settings: Settings
) -> list[Placement]:
    """Seat every student. The rooms must have enough seats for all of them."""
    seats_of = {room.id: usable_seats(room, settings.leave_gap) for room in rooms}
    student_count = sum(len(paper.students) for paper in papers)
    if student_count > sum(map(len, seats_of.values())):
        raise ValueError("There are not enough seats.")

    def plan_with(room_count: int) -> list[Placement]:
        used = {room.id for room in biggest_first[:room_count]}
        return _fill_rooms(
            [(room.id, seats_of[room.id]) for room in rooms if room.id in used],
            papers,
            settings,
        )

    def is_good(plan: list[Placement]) -> bool:
        return all(rule != Rule.NEVER for *_, rule in find_problems(plan, settings))

    # Taking the biggest rooms first needs the fewest.
    biggest_first = sorted(rooms, key=lambda room: -len(seats_of[room.id]))
    everything = len(rooms)
    if settings.use_all_rooms:
        return plan_with(everything)

    fewest, seats = 0, 0
    while seats < student_count:
        seats += len(seats_of[biggest_first[fewest].id])
        fewest += 1
    best = plan_with(fewest)
    if is_good(best) or fewest == everything:
        return best
    # More rooms mean more empty seats to keep students apart. If even all rooms
    # aren't enough, use them all. Otherwise find the smallest number that works,
    # halving the range each time (binary search).
    best = plan_with(everything)
    if not is_good(best):
        return best
    too_few, enough = fewest, everything
    while enough - too_few > 1:
        middle = (too_few + enough) // 2
        plan = plan_with(middle)
        if is_good(plan):
            best, enough = plan, middle
        else:
            too_few = middle
    return best


def _fill_rooms(
    rooms: Sequence[tuple[int, list[Seat]]], papers: Sequence[Paper], settings: Settings
) -> list[Placement]:
    waiting = [list(paper.students) for paper in papers]
    room_sizes = share_out(sum(map(len, waiting)), [len(seats) for _, seats in rooms])
    placements = []
    for (room_id, seats), size in zip(rooms, room_sizes, strict=True):
        counts = share_out(size, [len(students) for students in waiting])
        seats = sort_seats(seats, settings.fill_order)
        for seat, paper in zip(
            seats, choose_papers(seats, counts, settings), strict=True
        ):
            if paper is not None:
                student_id = waiting[paper].pop(0)
                placements.append(
                    Placement(room_id, seat, papers[paper].id, student_id)
                )
    return placements


def add_students(
    rooms: Sequence[Room],
    students: Sequence[tuple[int, int]],
    placements: Sequence[Placement],
    settings: Settings,
) -> list[Placement]:
    """Seat (student, paper) pairs in the empty seats. Nobody else moves.

    The result is shorter than the list of students if there are too few seats.
    """
    taken = {(p.room_id, p.seat): p.paper_id for p in placements}
    used_rooms = {p.room_id for p in placements}
    order = []  # every seat, in the order in which rooms are filled
    neighbours = defaultdict(list)
    for room in rooms:
        seats = sort_seats(usable_seats(room, False), settings.fill_order)
        order += [(room.id, seat) for seat in seats]
        for first, second, direction in find_neighbours(seats):
            a, b = (room.id, seats[first]), (room.id, seats[second])
            neighbours[a].append((b, direction))
            neighbours[b].append((a, direction))

    # What it costs to put a paper on a seat, kept up to date as seats are taken.
    cost = defaultdict(int)
    beside_someone = set()

    def take(place: tuple[int, Seat], paper_id: int) -> None:
        for other, direction in neighbours[place]:
            cost[other, paper_id] += WEIGHTS[settings.rule(direction)]
            if direction == Direction.SIDE:
                beside_someone.add(other)

    for place, paper_id in taken.items():
        take(place, paper_id)

    added = []
    for student_id, paper_id in students:
        free = [
            place
            for place in order
            if place not in taken
            and not (settings.leave_gap and place in beside_someone)
        ]
        if not free:
            break
        # Breaking "never" is worst. Opening an unused room comes next, because it
        # needs another invigilator. min() takes the first of several equal ones.
        best = min(
            free,
            key=lambda place: (
                cost[place, paper_id] // WEIGHTS[Rule.NEVER],
                place[0] not in used_rooms,
                cost[place, paper_id],
            ),
        )
        taken[best] = paper_id
        used_rooms.add(best[0])
        take(best, paper_id)
        added.append(Placement(*best, paper_id, student_id))
    return added


def find_problems(
    placements: Sequence[Placement], settings: Settings
) -> list[tuple[Placement, Placement, Direction, Rule]]:
    """Every pair of neighbours with the same paper, unless the rule allows it."""
    by_room = defaultdict(list)
    for placement in placements:
        by_room[placement.room_id].append(placement)

    problems = []
    for group in by_room.values():
        for first, second, direction in find_neighbours([p.seat for p in group]):
            rule = settings.rule(direction)
            if rule != Rule.ALLOW and group[first].paper_id == group[second].paper_id:
                problems.append((group[first], group[second], direction, rule))
    return problems


def count_problems(problems: Sequence[tuple]) -> Counter:
    return Counter(rule for *_, rule in problems)
