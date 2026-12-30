"""The seating engine on its own. These tests need no database."""

import pytest

from app.services.seating import (
    Bench,
    Direction,
    FillOrder,
    Paper,
    Placement,
    Room,
    Rule,
    Settings,
    add_students,
    count_problems,
    count_seats,
    find_neighbours,
    find_problems,
    make_plan,
    make_seat,
    share_out,
    sort_seats,
    usable_seats,
)


def make_room(room_id=1, rows=6, columns=(3, 3, 0, 3)):
    """0 is an aisle."""
    return Room(
        room_id,
        [
            Bench(row, column, seats)
            for row in range(1, rows + 1)
            for column, seats in enumerate(columns, start=1)
            if seats
        ],
    )


def make_papers(*sizes):
    return [
        Paper(number, [number * 1000 + i for i in range(size)])
        for number, size in enumerate(sizes, start=1)
    ]


def plan_and_count(rooms, papers, **settings):
    settings = Settings(**settings)
    plan = make_plan(rooms, papers, settings)
    # Whatever the settings are: everyone has one seat, and nobody shares one.
    everyone = [student for paper in papers for student in paper.students]
    assert sorted(p.student_id for p in plan) == sorted(everyone)
    assert len({(p.room_id, p.seat) for p in plan}) == len(plan)
    counts = count_problems(find_problems(plan, settings))
    return plan, counts[Rule.NEVER], counts[Rule.AVOID]


def neighbours(*seats):
    return [direction for *_, direction in find_neighbours(seats)]


def test_neighbours_on_benches_of_the_same_size():
    a = make_seat(2, 2, 2, 3)
    assert neighbours(a, make_seat(2, 2, 3, 3)) == [Direction.SIDE]
    assert neighbours(a, make_seat(2, 2, 1, 3)) == [Direction.SIDE]
    assert neighbours(a, make_seat(3, 2, 2, 3)) == [Direction.FRONT]
    assert neighbours(a, make_seat(1, 2, 2, 3)) == [Direction.FRONT]
    assert neighbours(a, make_seat(3, 2, 1, 3)) == [Direction.DIAGONAL]
    assert neighbours(a, make_seat(4, 2, 2, 3)) == []


def test_neighbours_across_benches():
    last = make_seat(1, 1, 3, 3)
    assert neighbours(last, make_seat(1, 2, 1, 3)) == [Direction.SIDE]
    assert neighbours(last, make_seat(2, 2, 1, 3)) == [Direction.DIAGONAL]
    assert neighbours(last, make_seat(1, 3, 1, 3)) == []  # an aisle between them


def test_neighbours_on_benches_of_different_sizes():
    # The middle one of three sits behind both students of a bench for two.
    middle = make_seat(2, 1, 2, 3)
    assert neighbours(make_seat(1, 1, 1, 2), middle) == [Direction.FRONT]
    assert neighbours(make_seat(1, 1, 2, 2), middle) == [Direction.FRONT]
    assert neighbours(make_seat(1, 1, 2, 2), make_seat(2, 1, 1, 3)) == []


def test_a_gap_is_left_on_a_bench_and_between_benches():
    room = make_room(rows=1, columns=(3, 3, 0, 2, 1))
    seats = [(seat.column, seat.number) for seat in usable_seats(room, True)]
    assert seats == [(1, 1), (1, 3), (2, 2), (4, 1), (5, 1)]
    assert Direction.SIDE not in neighbours(*usable_seats(make_room(), True))


@pytest.mark.parametrize(
    ("fill_order", "expected"),
    [
        (FillOrder.ROW, ["11", "12", "14", "21", "22", "24"]),
        (FillOrder.COLUMN, ["11", "21", "12", "22", "14", "24"]),
        (FillOrder.ZIGZAG, ["11", "12", "14", "24", "22", "21"]),
        (FillOrder.BLOCK, ["11", "12", "21", "22", "14", "24"]),
    ],
)
def test_fill_orders(fill_order, expected):
    seats = usable_seats(make_room(rows=2, columns=(1, 1, 0, 1)), False)
    ordered = sort_seats(seats, fill_order)
    assert [f"{seat.row}{seat.column}" for seat in ordered] == expected


def test_sharing_out_loses_nobody():
    assert share_out(10, [50, 25, 25]) == [5, 3, 2]
    assert share_out(1, [1, 1, 1]) == [1, 0, 0]
    assert share_out(0, [0, 0]) == [0, 0]


@pytest.mark.parametrize("fill_order", FillOrder)
@pytest.mark.parametrize("sizes", [(54, 54), (36, 36, 36), (48, 34, 26), (50, 50, 5, 3)])
def test_full_rooms_without_the_same_paper_side_by_side(fill_order, sizes):
    rooms = [make_room(1), make_room(2)]
    assert count_seats(rooms, False) == 108
    _, never, _ = plan_and_count(rooms, make_papers(*sizes), fill_order=fill_order)
    assert never == 0


def test_equal_papers_are_also_kept_apart_in_front_and_behind():
    assert plan_and_count([make_room()], make_papers(18, 18, 18))[1:] == (0, 0)


def test_every_rule_can_be_strict():
    rules = {"front_rule": Rule.NEVER, "diagonal_rule": Rule.NEVER}
    papers = make_papers(*[9] * 6)
    assert plan_and_count([make_room()], papers, **rules)[1] == 0


def test_seats_follow_the_student_list():
    rooms = [make_room(7), make_room(3)]
    plan, *_ = plan_and_count(rooms, make_papers(50, 40))
    for paper_id in (1, 2):
        students = [p.student_id for p in plan if p.paper_id == paper_id]
        assert students == sorted(students)
    # The rooms are filled in the order in which they were given.
    assert [p.room_id for p in plan] == sorted((p.room_id for p in plan), reverse=True)


def test_uses_as_few_rooms_as_possible():
    small, big = make_room(1, rows=2), make_room(2)
    papers = make_papers(20, 20)
    plan, *_ = plan_and_count([small, big], papers)
    assert {p.room_id for p in plan} == {2}
    plan, *_ = plan_and_count([small, big], papers, use_all_rooms=True)
    # In proportion to their 18 and 54 seats.
    assert [sum(p.room_id == room for p in plan) for room in (1, 2)] == [10, 30]


def test_uses_more_rooms_to_keep_students_apart():
    rooms = [make_room(1), make_room(2), make_room(3)]
    plan, never, _ = plan_and_count(rooms, make_papers(54))
    assert never == 0
    assert len({p.room_id for p in plan}) == 2


def test_everyone_gets_a_seat_even_if_rules_must_be_broken():
    _, never, _ = plan_and_count([make_room()], make_papers(54))
    assert never > 0


def test_too_few_seats():
    with pytest.raises(ValueError):
        make_plan([make_room()], make_papers(55), Settings())


def test_same_input_gives_the_same_plan():
    rooms, papers = [make_room(1), make_room(2, 5, (2, 4))], make_papers(40, 25, 10)
    assert make_plan(rooms, papers, Settings()) == make_plan(rooms, papers, Settings())


def test_late_students_get_the_best_empty_seat():
    room = make_room(rows=2, columns=(3,))
    sitting = [Placement(1, make_seat(1, 1, 1, 3), 1, 100)]
    [added] = add_students([room], [(7, 1)], sitting, Settings())
    assert (added.seat.row, added.seat.number) == (2, 2)  # not beside or behind
    [added] = add_students([room], [(7, 2)], sitting, Settings())
    assert (added.seat.row, added.seat.number) == (2, 1)  # another paper may


def test_late_students_open_a_new_room_only_if_needed():
    rooms = [make_room(1, 1, (3,)), make_room(2, 1, (3,))]
    sitting = [Placement(2, make_seat(1, 1, 1, 3), 1, 100)]
    added = add_students(rooms, [(7, 1), (8, 1)], sitting, Settings())
    assert [(p.room_id, p.seat.number) for p in added] == [(2, 3), (1, 1)]


def test_late_students_keep_the_gap_and_can_run_out_of_seats():
    room, late = make_room(rows=1, columns=(3,)), [(n, 1) for n in range(5)]
    assert len(add_students([room], late, [], Settings(leave_gap=True))) == 2
    assert len(add_students([room], late, [], Settings())) == 3
