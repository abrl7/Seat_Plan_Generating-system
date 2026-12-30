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

## 15. Sessions instead of JWT (2026-12-28)
**Choice:** the browser holds a random token, and the database knows whose it is.
Only a hash of the token is stored.
**Why:** deactivating an admin logs them out immediately.
**Alternative:** JWT needs no database query, but is hard to cancel before it
expires. It suits systems made of many separate services.

## 16. The token lives in an HttpOnly cookie (2026-12-28)
**Choice:** a cookie that JavaScript can't read (`HttpOnly`), that other websites
can't make changes with (`SameSite=Lax`), and that needs HTTPS (`Secure`).
**Why:** a malicious script can't steal the login.
**Alternative:** `localStorage`, which every script on the page can read.

## 17. Argon2 for passwords (2026-12-28)
**Choice:** store only an Argon2 hash.
**Why:** it is slow and uses a lot of memory on purpose, so guessing is expensive.
**Alternative:** bcrypt is also acceptable. Fast hashes such as SHA-256 are not,
for passwords.

## 18. Permissions follow the structure (2026-12-28)
**Choice:** `services/permissions.py` finds the faculty of any row by following
its parents. Rows in other faculties look as if they don't exist.
**Why:** one rule covers every table, and new tables only need a line in
`PARENTS`.
**Alternative:** a separate check in each endpoint, which is easy to forget.

## 19. Endpoints are closed by default (2026-12-28)
**Choice:** `main.py` requires a login for every router except health and auth. A
test reads the list of endpoints from the app and checks each one.
**Why:** forgetting a check should make an endpoint too strict, not public.
**Alternative:** add the check to each endpoint by hand.

## 20. One faculty per admin (2026-12-28)
**Choice:** `users.faculty_id`. The database checks that faculty admins have one
and super admins don't.
**Why:** this matches how the university works.
**Alternative:** a table linking admins to several faculties.

## 21. Accounts lock after wrong passwords (2026-12-28)
**Choice:** five wrong passwords lock an account for 15 minutes.
**Why:** it stops programs from trying thousands of passwords.
**Trade-off:** someone who knows an admin's email can lock them out for a while.
Limiting attempts by network address can be added in Phase 9.

## 22. Every building belongs to one faculty (2026-12-29)
**Choice:** `buildings.faculty_id` is required.
**Why:** each faculty at the university has its own buildings. The existing
permission rule then covers buildings and rooms with two extra lines.
**Alternative:** shared buildings, such as a central exam hall. If one appears, we
must decide who may manage it. Board exams can use any building either way.

## 23. One page for every list (2026-12-29)
**Choice:** `Explorer.jsx` shows both the university structure and the buildings.
`levels.js` describes what differs.
**Why:** listing, adding, editing and deleting work the same everywhere, so a fix
in one place fixes them all.
**Alternative:** a page per table, which is easier to customise but repeats code.
Pages that really differ, such as the classroom editor, will get their own.

## 24. Benches with a seat count, not one row per seat (2026-12-29)
**Choice:** the `benches` table stores each bench's position and number of seats.
**Why:** benches in one room differ in size. A seat is then "bench A2, seat 3", and
a unique constraint on bench and seat number can still stop two students from
getting the same one.
**Alternative:** a table with one row per seat. It adds thousands of rows and was
our first plan. Storing the layout as one JSON field would be simpler, but the
database couldn't refuse two benches in one position.

## 25. Gaps are simply missing benches (2026-12-29)
**Choice:** a position without a bench is a gap, and an empty column is an aisle.
**Why:** nothing extra to store. Students on both sides of an aisle are also not
next to each other in the grid, which is what the seating rules need.
**Alternative:** store aisles separately.

## 26. The whole layout is saved at once (2026-12-29)
**Choice:** taps change only the browser's copy. Save replaces all benches in one
transaction. Unsaved changes are kept in the browser's `localStorage`.
**Why:** classrooms often have a weak signal, and a half-finished layout is never
stored.
**Alternative:** save every tap, which fails whenever the signal does.

## 27. Optimistic locking for layouts (2026-12-29)
**Choice:** each save sends the version it was based on. If the room has a newer
version, the save is refused and the admin chooses which layout to keep.
**Why:** otherwise the second of two admins would wipe out the first one's work
without anyone noticing.
**Alternative:** lock the room while someone edits it. Then a forgotten open tab
would block everyone.

## 28. Roll numbers are text (2026-12-29)
**Choice:** `roll_number` is text, saved in capitals and unique across the university.
**Why:** nobody calculates with it, and as a number `007` would become `7`.
**Alternative:** use the roll number as the primary key. Then correcting a typo
would mean changing it in every table that refers to the student.

## 29. Students who leave become inactive (2026-12-29)
**Choice:** a status instead of deleting. Deleting is only for mistakes.
**Why:** old seat plans must still show who sat where.
**Alternative:** always delete, which leaves holes in old plans.

## 30. Students are listed in pages (2026-12-29)
**Choice:** the API returns 50 students at a time, plus the total.
**Why:** thousands of rows in one answer are slow to send and to show.
**Alternative:** continue after the last roll number seen (cursor pagination). It
stays fast with millions of rows, but can't show "51-100 of 2057" or jump to a page.

## 31. Search reads through all students (2026-12-29)
**Choice:** a plain "contains" search on roll number and name, without an index.
**Why:** PostgreSQL reads a few thousand students in milliseconds.
**Alternative:** a trigram index (`pg_trgm`), worth adding if search becomes slow.

## 32. Test data has its own faculty (2026-12-29)
**Choice:** a command adds made-up students to a Test Faculty, and can remove it.
**Why:** they never mix with real students. Their emails use `example.com`, which is
reserved for examples, so no real person can receive one.
**Alternative:** fill the existing faculties, which is hard to undo safely.

## 33. Imports save every row or none (2026-12-29)
**Choice:** one problem in the file stops the whole import.
**Why:** nobody has to work out which half was saved. Importing a file twice gives
the same result as once, so trying again is always safe.
**Alternative:** save the good rows and list the bad ones, which leaves the admin
with a second file to make.

## 34. An empty cell changes nothing (2026-12-29)
**Choice:** a blank email or section keeps what an existing student already has.
**Why:** a list without emails must not erase the ones collected earlier.
**Alternative:** treat the file as the full truth. Emails can still be removed by
editing the student.

## 35. The browser reads the file and sends its text (2026-12-29)
**Choice:** the CSV travels as JSON, like every other request.
**Why:** other websites can make a browser send forms, but not JSON to our API. A
normal file upload is a form, so it would weaken that protection. It would also
need another library.
**Alternative:** a file upload, which suits large files better. Student lists are
small.

## 36. CSV, not Excel files (2026-12-29)
**Choice:** admins save their list as CSV UTF-8.
**Why:** Python reads CSV without extra libraries, and there are no formulas,
hidden sheets or merged cells to handle.
**Alternative:** read `.xlsx` directly. Worth adding if saving as CSV annoys people.

## 37. Papers link to batches, not to students (2026-12-30)
**Choice:** a paper stores its batches. Its students are found when needed.
**Why:** everyone in a batch sits the same paper. A student added later is included
automatically, while a stored list would go out of date.
**Alternative:** one row per student and paper, needed only if students could choose
subjects. Resitting students will be added one by one.

## 38. One paper per batch per date, checked by the server (2026-12-30)
**Choice:** the server locks the batches, then looks for another paper on that date
in any exam.
**Why:** there is one shift per day. The lock stops two admins from adding a paper
for the same batch at the same moment.
**Alternative:** a unique constraint. It is safer, but would need the date copied
into `paper_batches`, where it could disagree with the real one.

## 39. An exam date is its own table (2026-12-30)
**Choice:** exam, then dates, then papers.
**Why:** the rooms and the seat plan will belong to a whole date, not to one paper.
**Alternative:** a date column on each paper, with nowhere to put the rooms.

## 40. Board exams belong to no faculty (2026-12-30)
**Choice:** `faculty_id` is empty for them, and only super admins can reach them.
**Why:** they mix students of every faculty. The existing permission rule then hides
them from faculty admins without extra code.
**Alternative:** let faculty admins view them, which can be added when needed.

## 41. Barred students keep their seat (2026-12-30)
**Choice:** the app doesn't track who is barred, for example for unpaid fees.
**Why:** a bar can be lifted on the morning of the exam. An empty seat does no harm,
but a student without one does.
**Alternative:** leave them out, and find a seat by hand when that happens.

## 42. Two papers on one date is a warning (2026-12-30)
**Choice:** the app shows the student, but doesn't refuse the resit.
**Why:** the routine planner already prevents this, so it only happens by mistake. It
can also appear later, when a date moves or a student changes batch, so refusing it
in one place wouldn't be enough. Making a seat plan will need it fixed.
**Alternative:** refuse the resit, which would miss those later cases.

## 43. Clashes are found by looking only at resits (2026-12-30)
**Choice:** the check starts from the resitting students, not from all students.
**Why:** a batch can't have two papers on one date, so every clash involves a resit.
That is a few students instead of thousands.
**Alternative:** compare every student's papers, which is simpler to explain but
slower.

## 44. Rooms are chosen for a whole date (2026-12-30)
**Choice:** the admin chooses rooms for a date, not for each paper.
**Why:** papers will be mixed inside a room, so that neighbours have different ones.
**Alternative:** rooms per paper, which would put the same paper side by side.

## 45. One exam per room per date (2026-12-30)
**Choice:** a room used by one exam can't be chosen by another on that date. The
app shows which exam uses it, even a board exam that a faculty admin can't open.
**Why:** there is one shift per day, and each plan must know that its seats are free.
Without the name, the admin wouldn't know whom to ask.
**Alternative:** share a room between two exams, which would need one plan for both.

## 46. Too few seats is a warning at this step (2026-12-30)
**Choice:** rooms can be saved even when seats are missing.
**Why:** the admin may still be adding rooms or waiting for students to be imported.
Making the seat plan will require enough seats.
**Alternative:** refuse to save, which gets in the way of unfinished work.

## 47. The seating engine is separate from the database (2026-12-30)
**Choice:** `services/seating.py` gets plain lists and returns seats.
**Why:** it can be tested in many situations in under a second, and changed without
touching the rest of the app.
**Alternative:** let it read the database itself, which makes every test slower and
harder to write.

## 48. Greedy first, then repair (2026-12-30)
**Choice:** give each seat the best paper at that moment, then swap seats while that
breaks fewer rules.
**Why:** it is short and fast (2,000 students in about 0.01 seconds), and with the
default rules it kept papers apart in every test where we expected that to be possible.
It doesn't promise the best possible plan, especially with very strict rules.
**Alternative:** a constraint solver such as OR-Tools. It can prove a plan is the best,
but it is a big extra dependency and can take much longer.

## 49. "Never" can still be broken as a last resort (2026-12-30)
**Choice:** if everyone fits but a rule can't be kept, make the plan and show each
problem. If there aren't enough seats, make no plan.
**Why:** the admin can judge a plan with a few problems, or add a room. A student
without a seat is never acceptable.
**Alternative:** refuse, which leaves the admin with nothing to look at.

## 50. A plan is stored, and only warns when it is out of date (2026-12-30)
**Choice:** store every seat and a copy of the benches, and compare a fingerprint.
**Why:** students must be able to trust a seat they were told. It may never move
because someone edited a room or added a student.
**Alternative:** work it out each time, as we do for student lists.

## 51. A plan is a draft or published (2026-12-30)
**Choice:** a published plan is locked, together with the date, papers and rooms it
depends on. Unpublishing unlocks everything.
**Why:** students rely on a seat they were told. Deleting a paper, for example, would
silently delete its seats. The server checks this, not only the buttons.
**Alternative:** only hide the buttons, which doesn't stop someone with an old page open.

## 52. Late students don't move anyone (2026-12-30)
**Choice:** an update removes those who left and gives new students the best empty seat.
**Why:** everyone else keeps the seat they know. The price is that late students can sit
out of roll number order.
**Alternative:** make a new plan, which can move hundreds of students for one.

## 53. A version for each change of a plan (2026-12-30)
**Choice:** a plan has a random version that changes with it. A request with an old one is
refused. This is optimistic locking, as with room layouts.
**Why:** a swap depends on who sits where. If someone else moved a student a moment ago,
the swap would do something the admin didn't see.
**Alternative:** let the last change win, which can silently undo a colleague's work.

## 54. Moves by hand can break the rules (2026-12-30)
**Choice:** warn and show a red frame, but allow it. Publishing such a plan asks first.
**Why:** the admin may have a reason the app doesn't know, such as a student who needs to
sit in front.
**Alternative:** refuse, which would force admins to work around the app.

## 55. The browser prints, not the server (2026-12-30)
**Choice:** printed pages are normal web pages with print styles. The browser prints them
or saves a PDF.
**Why:** no extra library, and the door page reuses the bench drawing from the app.
**Alternative:** make PDFs on the server. That gives full control over the pages, but
needs a large library and a second version of every drawing.

## 56. Only published plans can be printed or exported (2026-12-30)
**Choice:** the server refuses to print or export a draft.
**Why:** a draft can still change, and a printed draft could send students to the wrong
seat.
**Alternative:** print "DRAFT" across the page, which people can overlook.

## 57. Names only on pages for staff (2026-12-30)
**Choice:** the notice board and door pages show roll numbers. Attendance sheets and the
Excel file also show names.
**Why:** everyone can read a notice board, and students can find themselves by roll number.
**Alternative:** names everywhere, which shows more about students than is needed.

## 58. Excel files with openpyxl (2026-12-30)
**Choice:** make a real .xlsx file, and store every text as text.
**Why:** Excel would turn roll number 007 into 7 in a CSV file. It could also run a name
that starts with "=" as a formula, which is a known way to attack whoever opens the file.
**Alternative:** CSV, which needs no library but has both problems.

## 59. A door drawing is scaled with zoom, after measuring (2026-12-30)
**Choice:** measure the drawing in the browser and use CSS `zoom` until it fits one page.
**Why:** the first version used `transform: scale()`. It looked right on the screen, but
in a real PDF of a 20-row hall it lost 14 rows. Check print changes in a PDF.
**Alternative:** let a big room continue on a second page, which is hard to read on a door.

## 60. Emails go through a queue in PostgreSQL (2026-12-30)
**Choice:** the website adds emails to a table, and a separate worker sends them.
**Why:** sending hundreds of emails takes minutes, too long for a web request. The queue
survives a crash or restart, and it is saved together with everything else.
**Alternative:** Celery with Redis, which handles far more work but is two more things to
run. Or FastAPI's background tasks, which are lost when the server restarts.

## 61. Rather twice than never (2026-12-30)
**Choice:** the worker saves "sending", sends, then saves "sent". If it crashes in
between, the email is sent again after 10 minutes.
**Why:** nobody can be sure that an email goes out exactly once, because the crash can come
between sending and saving. A second copy is harmless. A missing one is not.
**Alternative:** never send again, so a student may not hear about their seat.

## 62. Sending to students needs its own setting (2026-12-30)
**Choice:** without a mail server, emails become files. With one, they all go to a test
address, until EMAIL_SEND_TO_STUDENTS is true.
**Why:** an email can't be taken back, so the safe choice must be the default.
**Alternative:** send to students as soon as there is a mail server.

## 63. Compare with what the student was last told (2026-12-30)
**Choice:** each email keeps the details it contained. A student needs a new one when
today's details or address are different.
**Why:** one rule covers first emails, moved seats, corrected addresses and pressing the
button twice.
**Alternative:** mark students by hand in every place that can change a seat, which is easy
to forget.

## 64. Emails go out at 8 am, or 2 hours before the exam (2026-12-30)
**Choice:** the earlier of the two, in Nepal time. An admin can change it for each date.
**Why:** 8 am is too late for an exam at 7 or 9 am.
**Alternative:** 30 minutes before every exam, which leaves no time to fix a problem.

## 65. The timer sends, but never publishes (2026-12-30)
**Choice:** if a plan isn't ready at the sending time, students get nothing and admins are
told. After publishing late, an admin presses the button.
**Why:** a person must look at a plan before hundreds of students rely on it.
**Alternative:** publish automatically, which could send out a plan with mistakes.

## 66. The worker is also the timer (2026-12-30)
**Choice:** every few seconds, the worker compares the clock with the exam dates, and saves
what it has done.
**Why:** no extra program. After a break it sees what is overdue and catches up.
**Alternative:** cron, which simply skips a run if the computer was off at that minute.

## 67. Check again after waiting for a lock (2026-12-30)
**Choice:** the timer locks the date, and only then looks whether the work is still to do.
**Why:** in a test with four workers, an admin got four reminders instead of one, because
one path gave up the lock and didn't look again.
**Alternative:** allow only one worker, which nothing would enforce.

## 68. Docker Compose for the whole app (2026-12-30)
**Choice:** one file describes the website, API, worker, database and backup.
**Why:** it runs the same on a Mac, a free server and an institute's own server, so the
app can move without changes.
**Alternative:** a hosting service such as Render. Its free plan has no workers, deletes
the database after a month, and stops the app when nobody uses it.

## 69. Caddy serves the website (2026-12-30)
**Choice:** Caddy sends the finished React files and passes `/api` to FastAPI.
**Why:** website and API share one address, so no CORS is needed and the login cookie works
as in development. Caddy also gets HTTPS certificates by itself.
**Alternative:** Nginx, which is more common but needs a second program for certificates.

## 70. Migrations run in their own container (2026-12-30)
**Choice:** `migrate` runs once, and the API and worker start only if it succeeded.
**Why:** if both ran the migrations at their start, they could do so at the same moment.
**Alternative:** run them by hand after each update, which is easy to forget.

## 71. Images take only what is on a list (2026-12-30)
**Choice:** `backend/.dockerignore` leaves out everything, and then allows four things.
**Why:** `.env` and student emails can't end up in an image, nor can a secret file that
someone adds later.
**Alternative:** list what to leave out, which fails when a file is forgotten.

## 72. The demo runs on Render, with its database at Neon (2026-12-30)
**Choice:** website and API at Render, PostgreSQL at Neon, all on free plans.
**Why:** no bank card for Oracle or Google Cloud. Render deletes its own free database after
a month, and Neon's has no time limit.
**Alternative:** everything at Render, with a new database every month.

## 73. Demo mode is a setting, with a second lock (2026-12-30)
**Choice:** `DEMO_MODE` is off by default. The daily reset also needs a mark in the database,
which the app sets only if the database is empty.
**Why:** one wrong setting must never delete real data.
**Alternative:** only the setting, or a separate copy of the app that would soon differ.

## 74. The demo resets when someone visits (2026-12-30)
**Choice:** the button checks the age of the data, and creates it again after 24 hours.
**Why:** the free server sleeps at night, so nothing could run at a fixed time.
**Alternative:** separate data for each visitor, which needs far more code.

## 75. Check the certificate of the database (2026-12-30)
**Choice:** `verify-full` for a database on another server.
**Why:** Neon's own example, `require`, encrypts the connection but doesn't check who is on
the other side.
**Alternative:** `require`, which works without a list of certificates.

## 76. GitHub runs all tests after every push (2026-12-30)
**Choice:** GitHub Actions, with a real PostgreSQL database.
**Why:** nobody has to remember it, and a fresh computer also finds packages missing from
`requirements.txt`. It is free for public repositories.
**Alternative:** tests before each merge, with branches and pull requests. Better for a
team, because a mistake never reaches `main`.

## 77. The demo waits for the tests (2026-12-30)
**Choice:** Render deploys only after the checks on GitHub pass (`checksPass`).
**Why:** a mistake in `main` doesn't break the public demo.
**Alternative:** deploy at once, which is a few minutes faster.

## 78. An exam date shows its next step (2026-12-30)
**Choice:** five steps at the top: papers, rooms, seat plan, published, emails. The first one
that isn't done is marked.
**Why:** an admin mainly wants to know if everything is ready. Before, the next thing to do
was far down on a long page.
**Alternative:** a separate page for each step. Then you can't see everything at once.

## 79. Rooms are shown as small maps (2026-12-30)
**Choice:** a drawing of each room, with one square per seat in the color of its paper. The
seats come with the plan, without names.
**Why:** you see at once how full and how mixed a room is. The server already reads all
seats to count the problems, so this needs only one small extra query.
**Alternative:** a request for each room, which means many requests for a large exam.

## 80. Plain CSS instead of a design library (2026-12-30)
**Choice:** our own styles in one file, with the colors as variables at the top.
**Why:** every page already shares a few components, so one file changes them all.
**Alternative:** Tailwind or MUI. Faster for a new app, but here every page would have to be
rewritten.

## 81. The font is part of the app (2026-12-30)
**Choice:** Atkinson Hyperlegible Next, installed with npm. Printed pages keep the font of
the computer.
**Why:** 0 and O look different, which matters for roll numbers. Our security rules block
fonts from other websites, and visitors' browsers don't contact Google. Door pages are
measured before printing, so their font must not arrive late.
**Alternative:** Google Fonts, or only the computer's own font.

## 82. The back button goes one level up (2026-12-30)
**Choice:** every page below the first level has a button at the top that names the page
above it. On a computer, the full path is beside it. On a phone, only the button is shown.
**Why:** the label is always true, also when you open a page from a bookmark. On a phone the
path needed several lines.
**Alternative:** going to the last page you saw. The browser's own button already does that,
and it can lead out of the app. Some design guides advise against a back button together with
a path. We keep both, because our pages go up to five levels deep.

## 83. A whole row opens its page (2026-12-30)
**Choice:** the link is stretched over its row with CSS, and an arrow shows that the row
opens something. Edit and Delete lie above it, in a quieter style.
**Why:** a large target is easy to hit, and it is still one normal link for the keyboard,
screen readers and "open in a new tab".
**Alternative:** a click handler on the row, which none of those would notice.

## 84. One box with the next step (2026-12-30)
**Choice:** below the five steps, a box says what to do now and has the button for it. There
is no box when a warning on the page already has the right button.
**Why:** a new user doesn't have to know the order of the work.
**Alternative:** a guided tour. People often skip those, and it helps only once.

## 85. The list of dates shows only what is cheap to know (2026-12-30)
**Choice:** each date shows "Next: choose rooms", "Draft seat plan" or "Published". It doesn't
say if a plan is out of date. The page of the date does.
**Why:** whether a plan exists needs one query for all dates. Checking if it is out of date
means collecting all students and rooms of each date.
**Alternative:** check every date, which makes the list slower with each one.
