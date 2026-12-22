# Exam Seat Plan Generator

A web app that helps a university seat students fairly during exams and tells
each student where to sit, replacing the notice board.

> **Status: planning.** No application code yet. Setup steps will be added with
> the first build phase.

## Main features (planned)

- **Dynamic classrooms:** admins build each room bench by bench. Benches in the
  same room can have different numbers of seats.
- **University structure:** faculties, departments, courses, batches and
  sections, with any number of each.
- **Seating constraints:** admins choose how seats are filled (row-wise,
  column-wise, block-wise, zigzag) and which rules apply (for example, students
  with the same paper must not sit side by side).
- **Notifications:** students get their room and seat by email.

## How it is organised

```
Faculty
├── Buildings → Rooms → Benches → Seats
└── Departments → Courses → Batches → Sections → Students

Exam (internal or board)
└── Exam day (one shift per day)
    ├── Papers → students sitting them
    ├── Rooms in use
    └── Seat plan → one seat per student
```

- Seating is based on the **paper** a student sits, not their course, because
  students from different courses can share a paper.
- **Internal exams** use the faculty's own buildings. **Board exams** can seat
  any student in any building of the university.
- A super admin manages everything. Faculty admins manage their own faculty.

## Tech stack

| Part | Choice |
|---|---|
| API and validation | FastAPI, Pydantic |
| Database | PostgreSQL, SQLAlchemy, Alembic |
| Frontend | React (JavaScript), Vite |

## Build phases

0. Project setup and database connection
1. Faculties, departments, courses, batches and sections
2. Login and admin roles
3. Buildings and the classroom editor
4. Students and CSV import
5. Exams, exam days and papers
6. Seating engine
7. Review, publish, print and Excel export
8. Email notifications
9. Deployment
