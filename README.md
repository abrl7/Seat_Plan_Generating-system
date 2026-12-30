# Exam Seat Plan Generator

[![Tests](https://github.com/abrl7/Seat_Plan_Generating-system/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/abrl7/Seat_Plan_Generating-system/actions/workflows/tests.yml)

Seats university students fairly during exams, and tells each of them by email where to
sit, instead of making them search a crowded notice board.

**[Try the live demo](https://seat-plan-demo.onrender.com)**: press **Try the demo**, no
account needed. The data is made up. The free server sleeps when nobody uses it, so the
first page can take a minute or two.

![An exam date: five steps, and a small map of each room, colored by paper](docs/images/seat-plan.png)

## What it does

- **Classrooms as they really are:** draw each room bench by bench, on a phone while
  standing in it. Benches can have different numbers of seats, gaps and broken places.
- **Fair seating by rules:** choose how students fill a room, and whether the same paper
  may be side by side, in front or behind, or diagonal.
- **Changes at the last minute:** move or swap students, or seat late ones without moving
  anyone else.
- **Printing and Excel:** notice board lists, door pages and attendance sheets.
- **Emails:** each student gets their room and seat. A timer sends them on the exam day,
  and reminds admins if a plan isn't ready.
- **Several admins:** each faculty manages only its own students, rooms and exams.

| Choose the rules | Draw a classroom on a phone | Print a page for the door |
|---|---|---|
| <img src="docs/images/rules.png" width="300" alt="Rooms and seating rules"> | <img src="docs/images/classroom-phone.png" width="160" alt="Bench editor on a phone"> | <img src="docs/images/door-page.png" width="260" alt="Door page of a room"> |

## How it's built

| Part | Choice |
|---|---|
| API and validation | FastAPI, Pydantic |
| Database | PostgreSQL, SQLAlchemy, Alembic |
| Frontend | React (JavaScript), Vite |
| Running it | Docker Compose with Caddy and daily backups. The demo uses Render and Neon |

```
Browser -> React website -> FastAPI -> PostgreSQL <- worker -> emails
```

Some problems I found interesting:

- **Seating:** a fast first plan, then a repair step that swaps seats while that breaks
  fewer rules. If a rule can't be kept, the app shows where.
  ([why](docs/decisions.md#48-greedy-first-then-repair-2026-12-30))
- **Emails that survive a crash:** the queue is a table in PostgreSQL, and several workers
  can share it. ([why](docs/decisions.md#60-emails-go-through-a-queue-in-postgresql-2026-12-30))
- **Two admins at once:** nobody overwrites the other's changes without noticing.
  ([why](docs/decisions.md#27-optimistic-locking-for-layouts-2026-12-29))
- **A demo that deletes its data every day,** but can never do that to a real database.
  ([why](docs/decisions.md#73-demo-mode-is-a-setting-with-a-second-lock-2026-12-30))

About 300 backend tests run against a real PostgreSQL database. All 85 design decisions,
with reasons and alternatives, are in [docs/decisions.md](docs/decisions.md).

## Contents

- **Run it:** [setup](#setup), [start the app](#running-the-app),
  [Docker](docs/deployment.md), [public demo](docs/demo.md), [checks](#checks),
  [troubleshooting](#troubleshooting)
- **Use it:** [admins](#admin-accounts), [students](#students), [exams](#exams),
  [seat plans](#seat-plans), [classrooms](#setting-up-a-classroom)
- **Change it:** [project layout](#project-layout),
  [data](#how-the-data-is-organised), [backend guide](backend/README.md)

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

### 4. Create the first super admin

There is no sign-up page and no default password. This command asks for an email,
a name and a password:

```bash
cd backend && .venv/bin/python -m app.create_admin
```

It also lets you back in if every super admin is ever locked out.

## Admin accounts

| Action | Super admin | Faculty admin |
|---|---|---|
| Manage faculties and admin accounts | Yes | No |
| Manage departments, courses, batches, sections and students | All faculties | Own faculty only |
| Manage buildings, rooms and bench layouts | All faculties | Own faculty only |
| Manage internal exams | All faculties | Own faculty only |
| Manage board exams | Yes | No |
| Publish seat plans | Yes | Internal exams of their faculty |

- A super admin adds other admins with a temporary password, which must be changed
  at the first login. Forgotten passwords are reset the same way.
- Accounts are deactivated, not deleted.
- A login lasts 8 hours. Five wrong passwords lock an account for 15 minutes.

## Students

Open **Structure** and go down to a section to add and edit its students. The
**Students** page searches all students you can reach by roll number or name.

- A roll number is unique across the whole university. Email is optional, but
  students without one can't be notified.
- When a student leaves, edit them and set the status to **Left**. Delete only
  students added by mistake.

### Import a whole batch

1. In Excel, make a list with these headings in the first row, then choose
   **Save As → CSV UTF-8**:

   ```text
   roll_number,full_name,email,section
   ```

2. Open the batch in **Structure**, then **Import students from a CSV file**.
3. Check the preview, then press **Save**. Until then, nothing is changed.

| In the file | What happens |
|---|---|
| A new roll number | The student is added |
| A roll number already in this batch | Their name, email and section are updated |
| An empty email or section | An existing student keeps what they have |
| A student is missing from the file | Nothing. An import never deletes |
| Any row has a problem | Nothing is saved until you fix it |

Before typing roll numbers in Excel, format the column as **Text**. Otherwise Excel
turns `007` into `7`, which the app can't notice.

**Never put real student lists in this folder.** Git ignores `.csv` and Excel files
here as a safety net, but keep the real ones somewhere else.

To try the app with about 2,000 made-up students and 12 rooms in a separate Test
Faculty:

```bash
cd backend && .venv/bin/python -m app.manage_test_data create
```

Use `remove` instead of `create` to delete them again.

## Exams

1. Open **Exams** and add one, for example "First Term 2027". An **internal** exam is
   for one faculty. A **board** exam can include every batch of the university.
2. Open the exam and add its dates. There is one shift per date.
3. Add the papers of each date, and choose the batches sitting each one. Courses
   with the same question paper share one paper.

4. Open a date to choose its rooms. The app compares their seats with the number of
   students.
5. Open a paper to see everyone sitting it. Add **resitting students** there, by roll
   number or name. They are listed first.

- The routine shows a **warning** when a student has two papers on one date, for
  example a resit and their own batch's paper.
- A room can be used by only one exam per date. Internal exams use their faculty's
  own buildings, and board exams can use any.
- A batch can sit only one paper per date, also across different exams.
- The number of students updates by itself when students are added or leave.
- An exam's kind and faculty can't be changed later. Create a new exam instead.
- Dates use the international calendar (AD).

## Seat plans

1. Open an exam date, choose enough rooms and press **Save**.
2. Under **Seat plan**, choose the rules and press **Make the seat plan**.
3. Each room appears as a small map, colored by paper. Open one to see who sits where.

The five steps at the top show what is done. The box below them has the button for the
next one. Once there is a plan, you find the rooms and rules again under **Change the
plan**.

**Finding your way:** a row with an arrow opens a page, and the button at the top goes one
level back. In a room of a plan, **Previous** and **Next** open the other rooms.

| Setting | What it does |
|---|---|
| Seat students | The path taken through the room: column by column, row by row, zigzag (every second row runs backwards) or block by block (the benches between two aisles) |
| Same paper side by side, in front or behind, diagonally | **Never** is broken only if a student would otherwise have no seat. **Avoid** gives way more easily. **Allow** ignores it |
| Seats on a bench | Use every seat, or leave a gap between students |
| Rooms | Use as few as possible, or spread students over all chosen rooms |

- Students keep the order of the list, with resitting ones first.
- If a rule can't be kept, the app still makes the plan, and marks the students with a
  red frame. More rooms or more different papers help.
- It makes no plan if there are too few seats, or if a student has two papers that day.
- A plan doesn't change by itself. If students, papers, rooms or benches change later,
  the app says that the plan is out of date.

### Change and publish a plan

A new plan is a **draft**. You can change it until you publish it.

- **Find a student:** search for a roll number or name under the maps of the rooms.
- **Move a student:** open the room, choose the student, then choose an empty seat, or
  another student to swap with. To use another room, pick it at the bottom of the
  screen first. The app warns you if neighbours now have the same paper.
- **Seat new students:** if students were added or left, this button updates the plan
  without moving anyone else. If benches changed, make a new plan instead.
- **Publish:** this locks the plan, and the papers and rooms of that date. A plan that is
  out of date can't be published.
- **After publishing:** for a late student, choose **Unpublish**, then **Seat new
  students**, then **Publish** again.

Making a new plan undoes all changes by hand. The app tells you how many there are.

### Print and export

Publish the plan first. Then open the exam date and look under **Print and export**.

| Page | For | Shows names |
|---|---|---|
| Notice board list | Students: all roll numbers by room | No |
| Room door pages | Students: the benches of one room on one page | No |
| Attendance sheets | Invigilators: a list to sign, with seats | Yes |
| Excel file | The exam office: every student, and a count for each room | Yes |

- **Print or save as PDF** opens the browser's print window. Choose A4 there. To get a PDF,
  choose "Save as PDF" as the printer.
- To print only one room again, choose it at the top of the page.
- The drawing of a room always fits on one page, so letters are very small for a hall
  with hundreds of seats. Print those on A3, or use the notice board list.
- If you change a published plan, print the pages again.

### Email students their seats

Publish the plan, open the exam date, and press **Email the students**. **Send emails**
puts them in a queue, and the **worker**, a separate program, sends them. Start it in
its own terminal:

```bash
cd backend && .venv/bin/python -m app.worker
```

- Each student gets their own email with the paper, time, building, room, bench and seat.
- Pressing the button again is safe. Only students without a correct email get one.
- After a change to a published plan, only students whose details changed get a new one.
- If you change an exam's name or time, or rename a paper, building or room, open this
  page and send again.
- Unpublishing stops the emails that are still waiting.
- The page lists failed emails and students without an address.

**The timer sends emails by itself**, as long as the worker is running:

| When | What happens |
|---|---|
| 5 pm the day before sending | If the plan isn't ready, admins get a reminder |
| 1 hour before sending | If it still isn't ready, an urgent reminder |
| 8 am on the exam day, or 2 hours before the exam if that is earlier | Everyone who still needs an email gets it. If the plan isn't ready, nobody does, and admins are told |

- "Ready" means published and up to date. The timer never publishes a plan.
- Change the time of a date on the same page, up to 7 days before the exam.
- If you publish after the sending time, press **Send emails** yourself.
- Reminders go to the admins of the faculty, and for board exams to super admins. They
  also appear at the top of every page.
- All times are Nepal time. If the computer sleeps, the worker catches up when it wakes,
  unless the exam has already started.

**Emails start in test mode, so no student gets one by accident:**

| Settings in `backend/.env` | Where emails go |
|---|---|
| No `EMAIL_HOST` | Into files in `backend/outbox` |
| `EMAIL_HOST` and `EMAIL_TEST_ADDRESS` | All to your test address |
| Also `EMAIL_SEND_TO_STUDENTS=true` | To the students |

To try real sending with a new Gmail account:

1. Turn on 2-Step Verification for the account, then create an **app password** at
   https://myaccount.google.com/apppasswords. Gmail refuses the normal password here.
2. Fill in the `EMAIL_...` lines in `backend/.env`. `.env.example` shows them all.
3. Restart the API and the worker.
4. Send for an exam date with **few students**. In test mode, you get one email for each
   student, and Gmail limits how many an account can send in a day.

## Setting up a classroom

Open **Buildings**, then a building, then a room. It works on a phone, so you can
do it while standing in the room.

1. Enter the usual size, for example 8 rows of 5 benches with 3 seats. Or copy
   another room.
2. Choose a tool (a number of seats, gap or broken), then tap each bench that is
   different.
3. Tap a row or column heading to paint, copy or remove all of it. **An aisle is a
   column painted as gap.**
4. Press **Save**. Until then, your changes are kept only in this browser.

Benches are labelled from the front left: A1, A2, B1. Gaps get no number and empty
rows get no letter. Broken benches keep their label but don't count as seats.

If someone else saves the same room while you edit it, the app asks which layout
to keep.

## Running the app

Use two terminals, both starting from the project folder.

```bash
cd backend && .venv/bin/uvicorn app.main:app --reload
```

```bash
cd frontend && npm run dev
```

- App: http://localhost:5173
- Interactive API docs: http://localhost:8000/docs (log in with `/api/auth/login` there first)

After pulling new code, update the database with `alembic upgrade head` again.

To send emails, also start the worker in a third terminal:

```bash
cd backend && .venv/bin/python -m app.worker
```

### Public demo

See [docs/demo.md](docs/demo.md).

### With Docker

This starts the whole app as it runs on a server, with its own database. See
[docs/deployment.md](docs/deployment.md) for the first start, backups and updates.

```bash
docker compose up -d --build --wait
```

## Checks

The backend tests need PostgreSQL running and the `seatplan_test` database.

```bash
cd backend && .venv/bin/python -m pytest
```

```bash
cd frontend && npm test && npm run lint
```

GitHub runs all of this after every push to `main`
([tests.yml](.github/workflows/tests.yml)), and also builds the website and checks that no
migration is missing. Render updates the public demo only if everything passes. If a check
fails, open **Actions** on GitHub, choose the red run and then the red step.

## Troubleshooting

More backend problems and everyday tasks are in the [backend guide](backend/README.md).

| Problem | Fix |
|---|---|
| `db_password` error when the backend starts | Create `backend/.env` and set `DB_PASSWORD` |
| Login seems to work, but the login page comes straight back | Set `COOKIE_SECURE=false` in `backend/.env` and restart the backend. Safari needs this on your own computer |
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
    clock.py       The time at the university
    worker.py      Sends the emails, as a separate program
    errors.py      Errors that become responses such as 404 and 409
    security.py    Password hashing and login tokens
    create_admin.py  Creates a super admin from the Terminal
    manage_test_data.py  Adds or removes made-up students and rooms
    models/        Database tables
    schemas/       What the API accepts and returns
    services/      Rules and database work
    routers/       API endpoints, one file per table
  alembic/         Database migrations
  tests/
frontend/
  src/
    api.js         All calls to the backend
    levels.js      Describes the levels, such as faculty, building and room
    dates.js       Shows dates and times
    routine.js     Counts students, and says what each date needs
    seatPlan.js    Prepares a room of a seat plan for drawing
    steps.js       What is done for an exam date, and what comes next
    showPart.js    Scrolls to a part of a page and puts the focus there
    usePageTitle.js  Names the browser's tab
    index.css      All colors and styles
    printing.js    Prepares a published plan for printing
    layout.js      The classroom grid: painting, copying, labels and totals
    layoutDraft.js Keeps unsaved classroom changes in the browser
    pages/
    components/
compose.yaml       All containers of the app
deploy/
  backup.sh        Saves and restores the database
docs/
  deployment.md    Running the app with Docker
  demo.md          The free public demo on Render and Neon
  images/          Screenshots for this page
  decisions.md     Why we chose each option
render.yaml        Describes the public demo for Render
.github/workflows/ Automatic tests on GitHub
```

## How the data is organised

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

## Build phases

0. Project setup and database connection (done)
1. Faculties, departments, courses, batches and sections (done)
2. Login and admin roles (done)
3. Buildings, rooms and the classroom editor (done)
4. Students and CSV import (done)
5. Exams, papers and resitting students (done)
6. Rooms for each date and the seating engine (done)
7. Review, publish, print and Excel export (done)
8. Emails to students, timer and reminders (done)
9. Deployment with Docker, and a public demo (done)
10. New design with steps, room maps and clearer navigation (done)
