# Exam Seat Plan Generator

A small Flask web app that generates exam seating arrangements for a room.
Students from three groups (Computer, Science and Electrical roll-number ranges) are
interleaved so that neighbours sit with students from other groups, and the
result is saved as an Excel sheet per room.

## Features

- Admin login, add / edit / delete rooms (rows, columns, seat count)
- Generate a seat plan from roll-number ranges, skipping absent roll numbers
- View a room's plan in the browser or download it as `.xlsx`
- Students can search their roll number to find their room

## Getting started

Requires Python 3.10+.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cd matrix
python flask_app.py
```

Then open http://127.0.0.1:12345.

The app must be started from inside `matrix/`: it creates `room_details.db`
and writes Excel files to `static/excel/` relative to that folder. Neither is
committed to git.

Default admin login: `admin` / `admin` (hard-coded in `flask_app.py`, change it
before using the app anywhere real).

## Project layout

```
matrix/
  flask_app.py     Flask routes (entry point)
  matrix2.py       Seat-plan algorithm and Excel read/write (used by the app)
  matrix.py        Older version of the algorithm (not used)
  templates/       HTML pages
  static/          CSS, images, generated Excel files
```
