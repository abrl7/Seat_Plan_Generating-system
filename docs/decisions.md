# Design decisions

Each entry records what we chose, why, and what we could have done instead.

## 1. One institution (2026-12-22)
**Choice:** the app serves a single university.
**Why:** supporting many would add complexity to every table before we need it.
**Alternative:** many institutions in one app. If we sell it, each customer can
have their own copy and database first.

## 2. Seat by paper, not course (2026-12-22)
**Choice:** seating rules compare the paper each student is sitting.
**Why:** students from different courses can share a paper, and students on the
same course can have different ones.
**Alternative:** separate by course, as v1 did.

## 3. One shift per day (2026-12-22)
**Choice:** an exam has one entry per date.
**Why:** this is how the university runs exams, and it keeps room booking simple.
**Alternative:** several shifts per day. A migration can add them later.

## 4. PostgreSQL from the start (2026-12-22)
**Choice:** the same kind of database in development and production.
**Why:** strong constraints, and no surprises from switching later.
**Alternative:** SQLite needs no server, but behaves differently in places.

## 5. React with JavaScript (2026-12-22)
**Choice:** JavaScript.
**Why:** less to learn at once.
**Alternative:** TypeScript catches more mistakes before the code runs. Files can
be converted one at a time later.

## 6. Synchronous database code (2026-12-24)
**Choice:** normal `def` endpoints with ordinary SQLAlchemy sessions.
**Why:** easier to write and debug. FastAPI runs them in separate threads, so one
slow request doesn't block the others.
**Alternative:** `async` handles very large numbers of simultaneous users better,
but mistakes are harder to spot.

## 7. Settings in `.env` (2026-12-24)
**Choice:** the password lives in `backend/.env`, which Git ignores.
`.env.example` shows which settings are needed.
**Why:** anything committed stays in Git history, even after it is deleted.
**Alternative:** settings in code, which would leak the password.

## 8. Vite proxy instead of CORS (2026-12-24)
**Choice:** in development, Vite forwards `/api` requests to FastAPI.
**Why:** the browser sees one address, so no cross-origin rules are needed.
**Alternative:** allow the frontend's address with CORS settings in FastAPI.

## 9. Each table stores only its direct parent (2026-12-28)
**Choice:** a section knows its batch, a batch knows its course, and so on.
**Why:** each fact is stored once, so two copies can never disagree.
**Alternative:** also store the faculty on every table. Reading would be simpler,
but every copy would need updating.

## 10. The database refuses duplicates (2026-12-28)
**Choice:** unique constraints in PostgreSQL. `services/crud.py` turns their
errors into readable messages.
**Why:** two admins saving at the same moment could both pass a check in Python.
**Alternative:** check first, then save, which leaves that gap open.

## 11. Parents in use can't be deleted (2026-12-28)
**Choice:** `RESTRICT` on every foreign key except a section's batch.
**Why:** one wrong click shouldn't delete a whole faculty.
**Alternative:** `CASCADE` deletes everything below. We use it only from batch to
section. A batch always has a section, so `RESTRICT` would make every batch
impossible to delete. In Phase 4, students must use `RESTRICT` on their section,
so a batch with students still can't be deleted.

## 12. Every batch has at least one section (2026-12-28)
**Choice:** creating a batch also creates Section A, and the last section can't be
deleted.
**Why:** some courses are split into sections and some aren't. This way every
student belongs to a section, with no special case.
**Alternative:** let students belong directly to a batch, which every later
feature would have to handle separately.

## 13. One intake per year (2026-12-28)
**Choice:** a course has one batch per year.
**Why:** this is how the university admits students.
**Alternative:** an `intake_term` column for spring and fall, if that changes.

## 14. Tests use a real PostgreSQL database (2026-12-28)
**Choice:** a separate `seatplan_test` database. Each test's changes are undone.
**Why:** constraints are part of our rules, and only a real database checks them.
**Alternative:** fake sessions or SQLite, which would miss those errors.
