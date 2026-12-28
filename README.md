# Exam Seat Plan Generator

A web app that helps a university seat students fairly during exams and tells
each student where to sit, replacing the notice board.

> **Status: Phase 1.** Admins can manage faculties, departments, courses, batches
> and sections. Everything else below is planned. There is no login yet, so run
> the app only on your own computer.

## Planned features

- **Dynamic classrooms:** admins build each room bench by bench. Benches in the
  same room can have different numbers of seats.
- **University structure:** faculties, departments, courses, batches and
  sections, with any number of each.
- **Seating constraints:** admins choose how seats are filled (row-wise,
  column-wise, block-wise, zigzag) and which rules apply (for example, students
  with the same paper must not sit side by side).
- **Notifications:** students get their room and seat by email.

## Setup

You need Python 3.14, Node.js 24 and PostgreSQL 19. Other recent versions may
work but haven't been tested.

### 1. Create the database

This creates a database user for the app, then a database it owns. The first
command asks you to choose a password for the new user (twice), then both ask for
the password of `postgres`, the admin user from your PostgreSQL installation.

```bash
/Library/PostgreSQL/19/bin/createuser -h localhost -U postgres --pwprompt seatplan
/Library/PostgreSQL/19/bin/createdb -h localhost -U postgres -O seatplan -E UTF8 -T template0 seatplan
```

The path is for the macOS installer. If PostgreSQL is on your `PATH`, use just
`createuser` and `createdb`.

The tests need their own database, so they never touch your real data:

```bash
/Library/PostgreSQL/19/bin/createdb -h localhost -U postgres -O seatplan -E UTF8 -T template0 seatplan_test
```

### 2. Set up the backend

```bash
cd backend
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
cp .env.example .env
```

Open `backend/.env` and set `DB_PASSWORD` to the password you chose for
`seatplan`. Then bring the database up to date:

```bash
.venv/bin/alembic upgrade head
```

### 3. Set up the frontend

```bash
cd frontend
npm install
```

## Running the app

Use two terminals, both starting from the project folder.

```bash
cd backend && .venv/bin/uvicorn app.main:app --reload
```

```bash
cd frontend && npm run dev
```

- App: http://localhost:5173
- Interactive API docs: http://localhost:8000/docs

After pulling new code, update the database with `alembic upgrade head` again.

## Checks

The backend tests need PostgreSQL running and the `seatplan_test` database.

```bash
cd backend && .venv/bin/python -m pytest
```

```bash
cd frontend && npm run lint
```

## Troubleshooting

| Problem | Fix |
|---|---|
| `db_password` error when the backend starts | Create `backend/.env` and set `DB_PASSWORD` |
| Page says the server is not responding properly | Start the backend. If it is running, its terminal shows the reason |
| `relation "faculties" does not exist` in the backend terminal | Run `alembic upgrade head` |
| Not sure if the database is connected | Open http://localhost:8000/api/health |

## Project layout

```
backend/
  app/
    main.py        Creates the API and connects the routers
    config.py      Reads settings from .env
    database.py    Database connection and sessions
    errors.py      Errors that become 404 and 409 responses
    models/        Database tables
    schemas/       What the API accepts and returns
    services/      Rules and database work
    routers/       API endpoints, one file per table
  alembic/         Database migrations
  tests/
frontend/
  src/
    api.js         All calls to the backend
    levels.js      Describes the five levels, from faculty to section
    pages/
    components/
docs/
  decisions.md     Why we chose each option
```

## How the data will be organised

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

A course is a full degree such as BE Computer, not a subject. Every batch has at
least one section, so a new batch starts with Section A.

## Tech stack

| Part | Choice |
|---|---|
| API and validation | FastAPI, Pydantic |
| Database | PostgreSQL, SQLAlchemy, Alembic |
| Frontend | React (JavaScript), Vite |

## Build phases

0. Project setup and database connection (done)
1. Faculties, departments, courses, batches and sections (done)
2. Login and admin roles
3. Buildings and the classroom editor
4. Students and CSV import
5. Exams, exam days and papers
6. Seating engine
7. Review, publish, print and Excel export
8. Email notifications
9. Deployment
