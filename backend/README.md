# Backend guide

The API and database for the Exam Seat Plan Generator. This guide is for coming
back after a break. For the whole project and first-time setup on a new computer,
see the [main README](../README.md). For why things are the way they are, see
[docs/decisions.md](../docs/decisions.md).

**Every command here runs from the `backend/` folder.** `.venv/bin/` in front of a
command uses this project's own Python packages, so there is nothing to activate.

- [Start the app](#start-the-app)
- [Admin accounts](#admin-accounts)
- [Everyday commands](#everyday-commands)
- [Settings](#settings)
- [How the code is organised](#how-the-code-is-organised)
- [Rules to remember](#rules-to-remember)
- [Database tables](#database-tables)
- [API endpoints](#api-endpoints)
- [How to add or change something](#how-to-add-or-change-something)
- [Tests](#tests)
- [Troubleshooting](#troubleshooting)

## Start the app

PostgreSQL must be running. It normally starts with your Mac.

```bash
.venv/bin/uvicorn app.main:app --reload
```

| Address | What it is |
|---|---|
| http://localhost:8000/api/health | Shows whether the API and database work |
| http://localhost:8000/docs | Try every endpoint. Log in there first with `/api/auth/login` |
| http://localhost:5173 | The app itself. Start the frontend too: `cd ../frontend && npm run dev` |

After a `git pull`, run these two first. They do nothing if nothing changed.

```bash
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/alembic upgrade head
```

## Admin accounts

There is no sign-up page and no default password.

### Create a super admin

```bash
.venv/bin/python -m app.create_admin
```

It asks for an email, a full name and a password of at least 10 characters. The
password doesn't show while you type. You can run it again to add more.

### Add other admins

Log in as a super admin, open **Admins** and fill in the form. You choose a
temporary password and give it to them. They must change it at their first login.

### Someone can't log in

| Problem | What to do |
|---|---|
| An admin forgot their password | A super admin clicks **Reset password** on the Admins page |
| Too many wrong passwords | Wait 15 minutes, or reset the password, which also unlocks the account |
| You forgot your own, and another super admin exists | Ask them to reset it |
| Every super admin is locked out | Create a new one with the command above and a different email. Log in with it and reset the old account |

Passwords are stored only as hashes, so nobody can look one up, not even in
pgAdmin.

### Who can do what

| Action | Super admin | Faculty admin |
|---|---|---|
| Manage faculties | Yes | No |
| Manage admin accounts | Yes | No |
| Manage departments, courses, batches, sections and students | All faculties | Own faculty only |
| Manage buildings, rooms and bench layouts | All faculties | Own faculty only |
| Manage internal exams | All faculties | Own faculty only |
| Manage board exams | Yes | No |
| Publish seat plans | Yes | Internal exams of their faculty |
| Change their own password | Yes | Yes |

## Everyday commands

| I want to | Command |
|---|---|
| Start the API | `.venv/bin/uvicorn app.main:app --reload` |
| Start sending emails | `.venv/bin/python -m app.worker` |
| Create a super admin | `.venv/bin/python -m app.create_admin` |
| Add about 2,000 made-up students and 12 rooms | `.venv/bin/python -m app.manage_test_data create` |
| Remove them again | `.venv/bin/python -m app.manage_test_data remove` |
| Run all tests | `.venv/bin/python -m pytest` |
| Run one test file | `.venv/bin/python -m pytest tests/test_auth.py` |
| Update the database | `.venv/bin/alembic upgrade head` |
| See which migration the database is on | `.venv/bin/alembic current` |
| List all migrations | `.venv/bin/alembic history` |
| Check that the tables match the models | `.venv/bin/alembic check` |

### Back up and restore

Each command asks for the password in `.env`. A backup contains personal data and
password hashes, so keep it out of the project folder and never commit it.

```bash
/Library/PostgreSQL/19/bin/pg_dump -h localhost -U seatplan -Fc -f ~/seatplan.backup seatplan
```

**Restoring replaces the data you have now:**

```bash
/Library/PostgreSQL/19/bin/pg_restore -h localhost -U seatplan -d seatplan --clean --if-exists ~/seatplan.backup
```

## Settings

Settings live in `backend/.env`. Git ignores that file, so it exists only on this
computer. `.env.example` lists every setting. Restart the API after a change.

| Setting | Default | Meaning |
|---|---|---|
| `DB_PASSWORD` | none, required | Password of the database user |
| `DB_USER` | `seatplan` | Database user |
| `DB_NAME` | `seatplan` | Database name |
| `DB_HOST` | `localhost` | Where PostgreSQL runs |
| `DB_PORT` | `5432` | PostgreSQL's port |
| `DB_SSLMODE` | `prefer` | `verify-full` for a database on another server. Also needs the next setting |
| `DB_SSLROOTCERT` | none | File with trusted certificates |
| `DEMO_MODE` | `false` | **Never turn this on for real data.** Anyone can log in, and all data is deleted every day |
| `COOKIE_SECURE` | `true` | `true` sends the login cookie only over HTTPS. Set `false` on your own computer, never on a real server |
| `TIME_ZONE` | `Asia/Kathmandu` | Exam dates and times are meant in this time zone |
| `EMAIL_HOST` | none | Mail server, such as `smtp.gmail.com`. Without it, emails become files in `outbox/` |
| `EMAIL_PORT` | `587` | Port of the mail server |
| `EMAIL_USER` | none | Login name, usually the whole address |
| `EMAIL_PASSWORD` | none | For Gmail, an app password |
| `EMAIL_FROM` | none | The address students see as the sender |
| `EMAIL_TEST_ADDRESS` | none | Gets all emails until the next setting is `true` |
| `EMAIL_SEND_TO_STUDENTS` | `false` | `true` sends emails to real students |

The worker reads the same settings, so restart it too.

**Three different passwords are easy to mix up:**

| Password | Used for |
|---|---|
| `postgres` | The PostgreSQL administrator. Needed in pgAdmin and to create databases. The app never uses it |
| `seatplan` | The app's own database user. This one goes in `.env` |
| Your admin password | Logging in to the website |

To change the `seatplan` password, use pgAdmin: **Login/Group Roles → seatplan →
Properties → Definition**. Then update `.env`.

## How the code is organised

A request passes through these layers, and the answer comes back the same way:

```
Browser → routers/ → services/ → models/ → PostgreSQL
             ↑
          schemas/ checks the input and shapes the answer
```

| Place | Its question |
|---|---|
| `app/routers/` | What did the browser ask for? |
| `app/schemas/` | Is the input valid? |
| `app/services/` | What should happen, and is it allowed? |
| `app/models/` | How is it stored? |

**Where does new code go?** If a rule would still apply without a website, for
example in a script, it belongs in `services/`.

The files worth knowing:

| File | What it does |
|---|---|
| `app/main.py` | Creates the app, connects the routers and turns our errors into status codes |
| `app/routers/common.py` | The checks: logged in, password changed, super admin |
| `app/services/permissions.py` | Decides which rows an admin can reach. **The most important file for security** |
| `app/services/auth.py` | Login, logout, the lock and changing a password |
| `app/services/users.py` | Admin account rules |
| `app/services/academic.py` | Batch and section rules |
| `app/services/students.py` | Searching students, one page at a time |
| `app/services/student_import.py` | Checking and importing a CSV file |
| `app/services/test_data.py` | The made-up students and rooms of the Test Faculty |
| `app/services/exams.py` | Exam rules, the routine, and one paper per batch per date |
| `app/services/sittings.py` | Who sits a paper, resitting students, and clashes |
| `app/services/seating.py` | The seating engine. It knows nothing about the database |
| `app/services/plans.py` | Collects what the engine needs, and stores and reads plans |
| `app/services/plan_changes.py` | Moving students, seating late ones, and publishing |
| `app/services/emails.py` | Which students need an email, and what it says |
| `app/services/email_timer.py` | When emails go out by themselves, and reminders to admins |
| `app/services/mailer.py` | Hands one email to a mail server, or writes it to a file |
| `app/worker.py` | Sends the emails in the queue |
| `app/services/demo.py` | The public demo: login without a password, and the daily reset |
| `app/services/plan_export.py` | Published plans for printing, and the Excel file |
| `app/services/availability.py` | Stops a batch or room from being used twice on one date |
| `app/services/exam_rooms.py` | The rooms of an exam date |
| `app/services/layouts.py` | Reading and saving a room's benches |
| `app/services/crud.py` | Create, update and delete steps that tables share, and the messages for duplicates |
| `app/security.py` | Password hashing and login tokens |
| `app/database.py` | The database connection |

## Rules to remember

**Structure**
- A course is a full degree, such as BE Computer. It is not a subject.
- A new batch gets Section A automatically, and its last section can't be deleted.
- A course has one batch per year.
- Something that still has children can't be deleted. The exceptions are a
  batch, which takes its sections with it, and a room, which takes its benches.
- Roll numbers and emails are unique across the university. Roll numbers are text
  in capitals, with letters, numbers and `. / _ -`.
- An import adds and updates, but never deletes. One bad row stops all of it. An
  empty cell changes nothing. The preview and the save run the same code.
- An import takes up to 2,000 students (`MAX_ROWS` in `student_import.py`). To accept
  another heading, add it to `HEADINGS` in the same file.
- A student who leaves becomes inactive. Delete only those added by mistake.
- A batch or section with students can't be deleted.
- The test data lives in a faculty with the code `TEST`. Removing it stops, and
  removes nothing, if you added your own students, buildings or admins there.
- Every building belongs to one faculty. Room names must be unique within a
  building, but two buildings can both have a room 101.
- Floor 0 is the ground floor, and basements are below 0.
- A room has up to 30 rows and 20 columns, and a bench has 1 to 6 seats. These
  limits are in three places: `app/models/venues.py`, `app/schemas/venues.py` and
  `frontend/src/layout.js`. Changing them also needs a migration.
- A position without a bench is a gap. An empty column is an aisle.
- Saving a layout replaces all benches of the room and raises its
  `layout_version`. A save based on an older version is refused.
- An internal exam has a faculty and takes only its batches. A board exam has none
  and takes any batch. Only super admins see board exams.
- On one date, a batch sits at most one paper, and a room is used by at most one
  exam. `services/availability.py` checks both, across all exams.
- Deleting an exam date deletes its papers. An exam with dates can't be deleted, nor
  can a batch with papers.
- An exam date has at most one seat plan, and a new one replaces it.
- A plan keeps its own copy of the benches, so later changes to a room don't alter it.
- A plan stores a fingerprint of the students, papers and benches it was made from. If
  today's is different, the plan is out of date. See `PlanInput` in `services/plans.py`.
- The same input always gives the same plan, because the engine uses nothing random.
- A student or room in a seat plan can't be deleted.
- A plan is a draft or published. While it is published, its date, papers and rooms are
  locked. Any function that could change them must start with `lock_draft_day` in
  `services/availability.py`. Students and resits can still change, which makes the plan
  out of date.
- A plan gets a new random `version` with every change. A move, an update or publishing
  is refused if the admin was looking at an older version.
- The API never sends emails. It adds them to the `emails` table, and the worker sends
  them. Two workers never take the same email.
- An email is sent only while the plan has the version it was written for, and only
  before the exam starts.
- The timer does each stage of a date once, and saves that in `email_timers`. A change
  of the sending time starts the stages again. The times are at the top of
  `services/email_timer.py`.
- If the worker crashes in the middle of an email, that student may get it twice, about
  10 minutes later. We prefer that to a student who gets none.
- Emails of test mode don't count as sent once real sending is turned on.
- The demo resets only a database with a row in `demo_state`. It adds that row only to an
  empty database, and otherwise refuses to start.
- Only published plans can be printed or exported. Pages for students show roll numbers
  and never names.
- Bench labels such as B2 are worked out in two places: `label_benches` in
  `services/layouts.py` and `labelGrid` in the frontend's `layout.js`. Change both.
- Papers store their batches and resitting students. The full list is worked out when
  asked, so it is never out of date.
- Two papers on one date for one student is a warning, not an error. Only resitting
  students can have this problem.
- Someone resitting must be active, and in an internal exam, from its faculty.
- Codes and section names are saved in capitals. Emails are saved in lowercase.

**Accounts**
- A faculty admin has exactly one faculty. A super admin has none.
- Accounts are deactivated, never deleted. Deactivating logs the person out.
- There is always at least one active super admin.
- A faculty with admin accounts can't be deleted. Move those admins first.
- A login lasts 8 hours. Five wrong passwords lock an account for 15 minutes.
  Both numbers are at the top of `app/services/auth.py`.

**Security**
- Every endpoint needs a login, except health, login and logout.
- Rows in another faculty give "not found", so the app doesn't reveal they exist.

## Database tables

```
faculties → departments → courses → batches → sections → students
    ├────── buildings → rooms → benches
    ├────── exams → exam_days → papers → paper_batches → batches
    │                    │        └──── paper_resits → students
    │                    ├── exam_day_rooms → rooms
    │                    ├── emails → students
    │                    ├── email_timers
    │                    └── seat_plans → plan_rooms → seat_assignments → students
    └────── users → sessions
```

| Table | Holds |
|---|---|
| `faculties`, `departments`, `courses`, `batches`, `sections` | The university structure. Each stores only its direct parent |
| `students` | Roll number, name, email, section and whether they are active |
| `buildings`, `rooms` | Where exams happen |
| `benches` | Each bench's position, number of seats and whether it is broken |
| `exams`, `exam_days`, `papers` | An exam, its dates, and the papers on each date |
| `exam_day_rooms` | Which rooms each exam date uses |
| `seat_plans` | The settings and fingerprint of each plan, and when it was published |
| `plan_rooms` | The rooms of a plan, with a copy of their benches |
| `seat_assignments` | Which student sits in which seat |
| `emails` | Every email to a student, or reminder to an admin: waiting, sending, sent or failed |
| `email_timers` | The sending time chosen for a date, and what the timer already did |
| `demo_state` | One row in the demo's database, and none in any other |
| `worker_status` | One row: when the worker was last seen, and its problem |
| `paper_batches` | Which batches sit each paper |
| `paper_resits` | Which other students resit it |
| `users` | Admin accounts |
| `sessions` | Who is logged in now. Deleting a row logs that browser out |
| `alembic_version` | Which migration the database is on. Leave this one alone |

Use pgAdmin to look at data, but not to change tables. Table changes go through
migrations, or the code and database stop matching.

## API endpoints

`faculties`, `departments`, `courses`, `batches`, `sections`, `buildings` and
`rooms` all work the same way:

| Request | Does |
|---|---|
| `GET /api/departments?faculty_id=1` | List, optionally for one parent |
| `POST /api/departments` | Create |
| `GET /api/departments/5` | Show one |
| `PATCH /api/departments/5` | Change only the fields you send |
| `DELETE /api/departments/5` | Delete |

`students` works like this too, except that its list comes in pages.

The rest:

| Request | Does |
|---|---|
| `GET /api/students?search=ram&section_id=5&page=2` | Search students, 50 per page. All three parts are optional |
| `POST /api/batches/5/import-students` | Check a CSV file, or import it when `save` is true |
| `GET /api/rooms/5/layout` | The room's benches and layout version |
| `PUT /api/rooms/5/layout` | Replace all benches. Send the version you started from |
| `GET /api/exams`, `POST /api/exams` | List and add exams. `/api/exams/5` works like the others |
| `GET /api/exams/5/routine` | All dates, papers and batches of an exam |
| `GET /api/exams/5/batches` | The batches that can sit it |
| `POST /api/exam-days`, `PATCH` and `DELETE /api/exam-days/5` | Add, move or delete a date |
| `GET /api/exam-days/5` | A date with its papers, and the rooms it could use |
| `PUT /api/exam-days/5/rooms` | Replace the rooms of a date |
| `GET`, `PUT` and `DELETE /api/exam-days/5/plan` | Read, make or delete the seat plan |
| `GET /api/exam-days/5/plan/rooms/2` | One room of the plan, with every student |
| `GET /api/exam-days/5/plan/students?search=ram` | Where students sit |
| `PUT /api/exam-days/5/plan/students/9` | Move a student, or swap two |
| `GET /api/exam-days/5/plan/print` | A published plan with all rooms and students |
| `GET /api/exam-days/5/plan/excel` | The same as an Excel file |
| `GET /api/exam-days/5/emails` | How many emails are waiting, sent and failed |
| `POST /api/exam-days/5/emails` | Queue an email for each student who needs one |
| `PUT /api/exam-days/5/email-time` | Choose when they go out by themselves |
| `GET /api/reminders` | Seat plans that need this admin soon |
| `POST /api/exam-days/5/plan/update` | Seat new students and remove those who left |
| `POST /api/exam-days/5/plan/publish` and `/unpublish` | Lock or unlock the plan |
| `POST /api/papers`, `PATCH` and `DELETE /api/papers/5` | Add, change or delete a paper |
| `GET /api/papers/5/students` | Everyone sitting a paper, resits first |
| `POST /api/papers/5/resits`, `DELETE /api/papers/5/resits/7` | Add or remove a resitting student |
| `POST /api/auth/login`, `POST /api/auth/logout` | Log in and out |
| `GET /api/auth/me` | Who am I? |
| `POST /api/auth/password` | Change your own password |
| `GET /api/users`, `POST /api/users` | List and add admins (super admin) |
| `PATCH /api/users/5` | Change or deactivate an admin (super admin) |
| `POST /api/users/5/reset-password` | Set a temporary password (super admin) |
| `GET /api/health` | Is everything running? |

| Status code | Meaning |
|---|---|
| 400 | The request makes no sense, such as a faculty admin without a faculty |
| 401 | Not logged in, or a wrong email or password |
| 403 | Logged in, but not allowed |
| 404 | Doesn't exist, or belongs to another faculty |
| 409 | A duplicate, still in use, or changed by someone else meanwhile |
| 422 | A field is missing or invalid |
| 503 | The database isn't available (health check only) |

## How to add or change something

### Change a table

1. Edit the class in `app/models/`.
2. Let Alembic write the migration:
   ```bash
   .venv/bin/alembic revision --autogenerate -m "add phone to users"
   ```
3. **Read the new file** in `alembic/versions/`. Alembic can miss things. It sees a
   renamed column, for example, as one deleted and one added, which loses the data.
4. Apply it:
   ```bash
   .venv/bin/alembic upgrade head
   ```
5. Commit the model and the migration together.

`.venv/bin/alembic downgrade -1` undoes the last migration. That deletes any table
or column it added, **with the data inside**. Never edit a migration that has
already been merged. Make a new one instead.

### Add a table

Use `departments` as the pattern:

1. Add the model, and import it in `app/models/__init__.py`. Otherwise Alembic
   won't see it.
2. Create the migration, as above.
3. Add its schemas and its router.
4. If it belongs to a faculty, add it to `PARENTS` in `app/services/permissions.py`.
5. Add its unique constraints to `DUPLICATE_MESSAGES` in `app/services/crud.py`.
6. Connect the router in `app/main.py`, in the group that needs a login.
7. Write tests, including one where an admin of another faculty tries to reach it.

## Tests

The tests use a separate database, `seatplan_test`, and undo every change, so your
real data is safe. If that database doesn't exist, create it. This asks for the
`postgres` password:

```bash
/Library/PostgreSQL/19/bin/createdb -h localhost -U postgres -O seatplan -E UTF8 -T template0 seatplan_test
```

| File | Checks |
|---|---|
| `test_health.py` | The health check |
| `test_academic.py` | Structure rules |
| `test_students.py` | Student rules, search, pages and the test data |
| `test_student_import.py` | CSV import, with many kinds of broken files |
| `test_exams.py` | Exams, dates, papers and who can sit them |
| `test_exam_rooms.py` | Rooms for a date |
| `test_seating.py` | The seating engine, without a database |
| `test_plans.py` | Making, storing and reading seat plans |
| `test_email_timer.py` | The timer, and who is reminded when |
| `test_demo.py` | The demo, and that it never deletes other data |
| `test_emails.py` | The email queue, the worker and mail server errors |
| `test_plan_export.py` | Printing and the Excel file |
| `test_plan_changes.py` | Moving students, late students and publishing |
| `test_sittings.py` | Resits, student lists and clashes |
| `test_venues.py` | Building and room rules |
| `test_layouts.py` | Saving bench layouts, including two admins at once |
| `test_auth.py` | Login, and that no endpoint is open by mistake |
| `test_users.py` | Admin account rules |
| `test_permissions.py` | That faculty admins can't reach other faculties |

## Troubleshooting

The Terminal running the API shows the full error. Read its last line first.

| Problem | Fix |
|---|---|
| `db_password` `Field required` when starting | `.env` is missing or has no `DB_PASSWORD`. Copy `.env.example` to `.env` if there is none |
| `password authentication failed for user "seatplan"` | The password in `.env` is wrong. See [Settings](#settings) |
| `connection refused` on port 5432 | PostgreSQL isn't running |
| `relation "users" does not exist` | Run `.venv/bin/alembic upgrade head` |
| `database "seatplan_test" does not exist` | Create it. See [Tests](#tests) |
| `Address already in use` | The API is already running in another Terminal. Find it with `lsof -i :8000` |
| `ModuleNotFoundError` | Run `.venv/bin/pip install -r requirements-dev.txt` |
| `no such file or directory: .venv/bin/...` | You aren't in `backend/`, or `.venv` hasn't been created. See the [main README](../README.md#2-set-up-the-backend) |
| The login page comes straight back after logging in | Set `COOKIE_SECURE=false` in `.env` and restart the API |
| `EMAIL_HOST is set, so these are needed too` | Fill in the settings it names, or empty `EMAIL_HOST` |
| Emails stay "Waiting to be sent" | Start the worker: `.venv/bin/python -m app.worker` |
| `The mail server refused the login` | For Gmail, use an app password, not the normal one |
| `CERTIFICATE_VERIFY_FAILED` when sending emails on a Mac | Python from python.org has no list of trusted certificates yet. Run `open "/Applications/Python 3.14/Install Certificates.command"` once, then restart the worker |
