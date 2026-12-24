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
