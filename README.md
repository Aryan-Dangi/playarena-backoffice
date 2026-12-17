# Question 2 - PlayArena Back-Office

A small back-office console app for the (fictional) **PlayArena Sports Academy**:
Cricket, Football, Badminton, Swimming and Tennis batches, students, enrollments
and instalment payments. It uses **Python 3.10+ and only the standard library**
(`sqlite3`, `abc`, `datetime`, `re`, `argparse`, ...). No `pip install` needed.

All names, phones and emails in this repo are made up (`@example.com`).

## Setup

```bash
git clone <this-repo> question2
cd question2

# optional - a virtual environment (no packages are installed anyway)
python -m venv .venv
.venv\Scripts\activate        # Windows
# source .venv/bin/activate   # macOS / Linux
```

## Run the app

```bash
python main.py            # first run creates playarena.db from schema.sql + seed.sql
python main.py --reset    # delete playarena.db and rebuild it from schema.sql + seed.sql
```

`playarena.db` is created next to `main.py` and is git-ignored.

### Menu

| Option | Action | Notes |
|-------:|--------|-------|
| 1 | Add Student | validates name, email, 10-digit phone, date of birth (>= 5 years, `InvalidAgeError`), emergency contact required if under 18; duplicate email -> `sqlite3.IntegrityError` |
| 2 | View Students | loads `Student` objects via `Student.from_row()` |
| 3 | Update Student Phone | the `phone` property setter rejects anything that isn't exactly 10 digits |
| 4 | Delete Student | shows how many enrollments/payments will cascade, asks for `YES` |
| 5 | Enroll Student in Batch | **one transaction**: `BEGIN IMMEDIATE` -> checks (`BatchFullError`, `DuplicateEnrollmentError`) -> INSERT enrollment -> INSERT first payment -> mark batch `Full` if it just filled -> `COMMIT`; any failure -> `ROLLBACK` (both are printed) |
| 6 | Record Payment | shows fee / paid / balance; rejects overpayment, cancelled or fully-paid enrollments |
| 7 | Reports | 1 revenue by sport, 2 students with balance due, 3 batch occupancy (Low/Medium/High), 4 top batches, 5 polymorphism demo, 6 unique sports & cities (sets), 7 batch summary |
| 0 | Exit | Ctrl+C or end-of-input (Ctrl+Z / Ctrl+D) also exits cleanly |

Bad input never crashes the app. Every action uses `try / except / else / finally`
and handles `ValueError`, `sqlite3.IntegrityError` and the custom exceptions.

## Run the SQL queries (`queries.sql`)

```bash
python run_queries.py                    # fresh in-memory DB from schema.sql + seed.sql, prints every result
python run_queries.py --db               # run against playarena.db (the UPDATE / DELETE will persist!)
python run_queries.py --constraint-demo  # run the deliberately failing INSERT kept at the end of schema.sql
```

If you have the `sqlite3` command-line shell installed:

```bash
sqlite3 playarena.db ".read queries.sql"
```

## Regenerate the sample output

```bash
python tools/capture_sample_output.py    # resets playarena.db, then writes docs/sample_output/*.txt
```

## Project structure

```
question2/
|-- README.md
|-- schema.sql              DDL: 6 tables, PK/FK (ON DELETE rules explained), UNIQUE, NOT NULL, CHECK, DEFAULT
|-- seed.sql                fictional data: 5 sports, 4 coaches, 6 batches, 15 students, 20 enrollments, 20 payments
|-- queries.sql             the 10 assessment queries (+ 2 report queries reused by the app)
|-- main.py                 menu-driven console app
|-- run_queries.py          runs queries.sql / the constraint demo
|-- app/
|   |-- __init__.py
|   |-- models.py           Person(ABC), Reportable(ABC), Student, Coach, Batch, Enrollment, Payment
|   |-- db.py               connection, init/reset, loaders, parameterised CRUD, transaction, reports
|   `-- exceptions.py       PlayArenaError, BatchFullError, InvalidAgeError, DuplicateEnrollmentError
|-- tools/
|   `-- capture_sample_output.py
`-- docs/
    |-- normalisation.md     flat sheet -> 1NF -> 2NF -> 3NF
    |-- er_diagram.md        Mermaid ER diagram + Salesforce junction-object mapping
    |-- sql_command_types.md DDL / DML / DQL / DCL / TCL + GRANT/REVOKE examples
    |-- ai_usage.md          AI usage note: tool, prompt, what was checked / changed
    |-- sample_output/       captured console output (.txt) for every menu option and error case
    `-- screenshots/         console screenshots for each menu option, the queries and the constraint demo
```

## Business rules and where they are enforced

| Rule | Database (`schema.sql`) | Python |
|------|-------------------------|--------|
| Capacity 5-30 | `CHECK (capacity BETWEEN 5 AND 30)` | `Batch.__init__` |
| Fee > 0, payment > 0 | `CHECK (fee > 0)`, `CHECK (amount > 0)` | `Batch`, `Payment` |
| Phone exactly 10 digits | `CHECK (length(phone)=10 AND phone NOT GLOB '*[^0-9]*')` | `Person.phone` setter |
| Student >= 5 years | - (SQLite CHECK can't use `date('now')`) | `Student.validate_age` -> `InvalidAgeError` |
| Under-18 needs emergency contact | pair must be both-or-neither | `Student.__init__` |
| No enrollment in Full/Closed batch | `status IN ('Open','Full','Closed')` | `db.enroll_student` -> `BatchFullError` |
| One enrollment per student per batch | `UNIQUE(student_id, batch_id)` | `DuplicateEnrollmentError` |
| Balance Due = Fee - Total Paid | computed in SQL (Query 10), never stored | `db.enrollment_balance` |

All SQL in `app/db.py` uses `?` placeholders. User input is never formatted into SQL text.
