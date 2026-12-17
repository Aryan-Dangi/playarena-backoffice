"""PlayArena Sports Academy - back-office console application.

Usage:
    python main.py           # creates + seeds playarena.db if it is missing
    python main.py --reset   # deletes playarena.db and rebuilds it from schema.sql + seed.sql

The app must never crash on bad input: every menu action is wrapped in
try / except / else / finally, and the main loop also catches
KeyboardInterrupt / EOFError so Ctrl+C or end-of-input exits cleanly.
"""

import argparse
import sqlite3
import sys

from app import db
from app.exceptions import (BatchFullError, DuplicateEnrollmentError,
                            InvalidAgeError, PlayArenaError)
from app.models import (ADULT_AGE, PAYMENT_MODES, Student, calculate_age,
                        demo_polymorphism, validate_phone)

# When input is piped (sample-output capture), echo what was "typed" so
# the transcript reads like an interactive session.
ECHO_INPUT = not sys.stdin.isatty()

MAIN_MENU = """
========== PlayArena Back-Office ==========
 1. Add Student
 2. View Students
 3. Update Student Phone
 4. Delete Student
 5. Enroll Student in Batch
 6. Record Payment
 7. Reports
 0. Exit
==========================================="""

REPORT_MENU = """
---------------- Reports ------------------
 1. Revenue by sport
 2. Students with balance due
 3. Batch occupancy (Low / Medium / High)
 4. Top batches
 5. Polymorphism demo (students + coaches)
 6. Unique sports and cities (sets)
 7. Batch summary (by batch id)
 0. Back
-------------------------------------------"""


def ask(prompt):
    value = input(prompt)
    if ECHO_INPUT:
        print(value)
    return value.strip()


def money(value):
    return f"Rs.{value:,.2f}"


# =====================================================================
# 1. Add Student
# =====================================================================
def add_student(conn):
    print("\n-- Add Student --")
    try:
        name = ask("Name: ")
        email = ask("Email: ")
        phone = validate_phone(ask("Phone (10 digits): "))
        dob = db.parse_date(ask("Date of birth (YYYY-MM-DD): "), "Date of birth")
        Student.validate_age(dob)                 # InvalidAgeError if under 5
        city = ask("City: ")
        ec_name = ec_phone = None
        if calculate_age(dob) < ADULT_AGE:
            print(f"Student is under {ADULT_AGE}: emergency contact is required.")
            ec_name = ask("Emergency contact name: ") or None
            ec_phone = ask("Emergency contact phone (10 digits): ") or None
        student = Student(name, email, phone, dob, city, ec_name, ec_phone)
        db.add_student(conn, student)
    except InvalidAgeError as exc:
        print(f"[Invalid age] {exc}")
    except ValueError as exc:
        print(f"[Input error] {exc}")
    except sqlite3.IntegrityError as exc:
        print(f"[Database constraint] {exc}  (is the email already registered?)")
    else:
        print(f"Student added with id {student.id}: {student}")
    finally:
        print("-- end Add Student --")


# =====================================================================
# 2. View Students
# =====================================================================
def view_students(conn):
    print("\n-- Students --")
    try:
        students = db.load_students(conn)
        counts = {r["student_id"]: r["n"] for r in conn.execute(
            "SELECT student_id, COUNT(*) AS n FROM enrollment GROUP BY student_id")}
    except (sqlite3.Error, ValueError) as exc:
        print(f"[Error] Could not load students: {exc}")
    else:
        if not students:
            print("No students found.")
        for s in students:
            print(f"  {s}  | enrollments: {counts.get(s.id, 0)}")
        print(f"Total: {len(students)} student(s)")
    finally:
        print("-- end View Students --")


# =====================================================================
# 3. Update Student Phone
# =====================================================================
def update_phone(conn):
    print("\n-- Update Student Phone --")
    try:
        sid = db.parse_int(ask("Student id: "), "Student id", min_value=1)
        student = db.get_student(conn, sid)
        if student is None:
            raise ValueError(f"No student with id {sid}.")
        print(f"Current phone for {student.name}: {student.phone}")
        student.phone = ask("New phone (10 digits): ")   # property setter validates
        db.update_student_phone(conn, sid, student.phone)
    except ValueError as exc:
        print(f"[Input error] {exc}")
    except sqlite3.IntegrityError as exc:
        print(f"[Database constraint] {exc}")
    else:
        print(f"Phone updated: {student.name} -> {student.phone}")
    finally:
        print("-- end Update Student Phone --")


# =====================================================================
# 4. Delete Student
# =====================================================================
def delete_student(conn):
    print("\n-- Delete Student --")
    deleted = False
    try:
        sid = db.parse_int(ask("Student id: "), "Student id", min_value=1)
        student = db.get_student(conn, sid)
        if student is None:
            raise ValueError(f"No student with id {sid}.")
        enr, pay = db.count_student_children(conn, sid)
        print(f"Deleting {student.name} will also remove {enr} enrollment(s) and "
              f"{pay} payment(s) (ON DELETE CASCADE).")
        if ask("Type YES to confirm: ").upper() != "YES":
            print("Delete cancelled.")
            return
        deleted = db.delete_student(conn, sid) == 1
    except ValueError as exc:
        print(f"[Input error] {exc}")
    except sqlite3.IntegrityError as exc:
        print(f"[Database constraint] {exc}")
    else:
        if deleted:
            left = conn.execute("SELECT COUNT(*) FROM enrollment WHERE student_id = ?",
                                (sid,)).fetchone()[0]
            print(f"Student {sid} deleted. Remaining enrollments for that id: {left}")
    finally:
        print("-- end Delete Student --")


# =====================================================================
# 5. Enroll Student in Batch  (one explicit transaction)
# =====================================================================
def enroll_student(conn):
    print("\n-- Enroll Student in Batch --")
    try:
        batches = db.load_batches(conn)          # dict {batch_id: Batch}
        print("Batches:")
        for batch in batches.values():
            print(f"  {batch}")
        sid = db.parse_int(ask("Student id: "), "Student id", min_value=1)
        bid = db.parse_int(ask("Batch id: "), "Batch id", min_value=1)
        if bid not in batches:
            raise ValueError(f"No batch with id {bid}.")
        print(f"Fee for {batches[bid].batch_name}: {money(batches[bid].fee)}")
        # Amount is only checked for being numeric here; the payment CHECK
        # constraint (amount > 0) is enforced by the database inside the
        # transaction, which then rolls back the enrollment as well.
        amount = db.parse_float(ask("First payment amount: "), "First payment amount")
        mode = db.parse_mode(ask(f"Mode (1=Cash 2=UPI 3=Card or type it): "))
        eid, pid, became_full = db.enroll_student(conn, sid, bid, amount, mode)
    except BatchFullError as exc:
        print(f"[Batch unavailable] {exc}")
    except DuplicateEnrollmentError as exc:
        print(f"[Duplicate enrollment] {exc}")
    except ValueError as exc:
        print(f"[Input error] {exc}")
    except sqlite3.IntegrityError as exc:
        print(f"[Database constraint] {exc}")
    else:
        print(f"Enrolled: enrollment {eid}, first payment {pid}."
              + (" Batch is now FULL." if became_full else ""))
    finally:
        print("-- end Enroll Student --")


# =====================================================================
# 6. Record Payment
# =====================================================================
def record_payment(conn):
    print("\n-- Record Payment --")
    try:
        eid = db.parse_int(ask("Enrollment id: "), "Enrollment id", min_value=1)
        info = db.enrollment_balance(conn, eid)
        if info is None:
            raise ValueError(f"No enrollment with id {eid}.")
        print(f"{info['student']} / {info['batch_name']}: fee {money(info['fee'])}, "
              f"paid {money(info['total_paid'])}, balance {money(info['balance'])}")
        amount = db.parse_float(ask("Amount: "), "Amount", min_value=0.01)
        mode = db.parse_mode(ask("Mode (1=Cash 2=UPI 3=Card): "))
        if mode not in PAYMENT_MODES:
            raise ValueError(f"Mode must be one of {', '.join(PAYMENT_MODES)} (got '{mode}').")
        pid, remaining = db.record_payment(conn, eid, amount, mode)
    except ValueError as exc:
        print(f"[Input error] {exc}")
    except sqlite3.IntegrityError as exc:
        print(f"[Database constraint] {exc}")
    else:
        print(f"Payment {pid} recorded. Remaining balance: {money(remaining)}")
    finally:
        print("-- end Record Payment --")


# =====================================================================
# 7. Reports
# =====================================================================
def report_revenue(conn):
    rows = db.revenue_by_sport(conn)
    print(f"  {'Sport':<12}{'Revenue':>14}")
    for r in rows:
        print(f"  {r['sport']:<12}{money(r['revenue']):>14}")
    print(f"  {'TOTAL':<12}{money(sum(r['revenue'] for r in rows)):>14}")


def report_balance(conn):
    rows = db.students_with_balance_due(conn)
    print(f"  {'Student':<12}{'Batch':<20}{'Fee':>12}{'Paid':>12}{'Balance':>12}")
    for r in rows:
        print(f"  {r['student']:<12}{r['batch_name']:<20}{money(r['fee']):>12}"
              f"{money(r['total_paid']):>12}{money(r['balance_due']):>12}")
    print(f"  {len(rows)} enrollment(s) with dues, total {money(sum(r['balance_due'] for r in rows))}")


def report_top(conn):
    n = db.parse_int(ask("How many batches? [5]: ") or "5", "Number of batches", 1, 100)
    for rank, r in enumerate(db.top_batches(n, conn), start=1):
        print(f"  {rank}. B{r['batch_id']} {r['batch_name']:<18} {r['sport']:<10} "
              f"{r['enrolled']}/{r['capacity']} ({r['occupancy_pct']}%)")


def report_polymorphism(conn):
    people = db.load_students(conn)[:3] + db.load_coaches(conn)
    demo_polymorphism(people)


def report_sets(conn):
    print(f"  Sports ({len(db.load_sports(conn))}): {', '.join(sorted(db.load_sports(conn)))}")
    print(f"  Cities ({len(db.load_cities(conn))}): {', '.join(sorted(db.load_cities(conn)))}")


def report_summary(conn):
    bid = db.parse_int(ask("Batch id: "), "Batch id", min_value=1)
    summary = db.get_batch_summary(bid, conn)
    if summary is None:
        raise ValueError(f"No batch with id {bid}.")
    for key, value in summary.items():
        print(f"  {key:<16}: {value}")


REPORTS = {
    "1": ("Revenue by sport", report_revenue),
    "2": ("Students with balance due", report_balance),
    "3": ("Batch occupancy", db.print_occupancy_summary),
    "4": ("Top batches", report_top),
    "5": ("Polymorphism demo", report_polymorphism),
    "6": ("Unique sports and cities", report_sets),
    "7": ("Batch summary", report_summary),
}


def reports_menu(conn):
    while True:
        print(REPORT_MENU)
        choice = ask("Report choice: ")
        if choice == "0":
            return
        if choice not in REPORTS:
            print(f"[Input error] '{choice}' is not a valid report option.")
            continue
        title, func = REPORTS[choice]
        print(f"\n== {title} ==")
        try:
            func(conn)
        except ValueError as exc:
            print(f"[Input error] {exc}")
        except sqlite3.Error as exc:
            print(f"[Database error] {exc}")
        else:
            print(f"== end {title} ==")
        finally:
            pass   # nothing to release: the connection is shared by the whole session


ACTIONS = {
    "1": add_student,
    "2": view_students,
    "3": update_phone,
    "4": delete_student,
    "5": enroll_student,
    "6": record_payment,
    "7": reports_menu,
}


def main(argv=None):
    parser = argparse.ArgumentParser(description="PlayArena back-office")
    parser.add_argument("--reset", action="store_true",
                        help="delete playarena.db and rebuild it from schema.sql + seed.sql")
    args = parser.parse_args(argv)

    try:
        created = db.init_db(reset=args.reset)
        conn = db.get_connection()
    except (sqlite3.Error, OSError) as exc:
        print(f"[Fatal] Could not prepare the database: {exc}")
        return 1
    print("Database created from schema.sql + seed.sql." if created
          else "Using existing database playarena.db.")

    try:
        while True:
            print(MAIN_MENU)
            choice = ask("Choose an option: ")
            if choice == "0":
                print("Goodbye!")
                break
            action = ACTIONS.get(choice)
            if action is None:
                print(f"[Input error] '{choice}' is not a valid option. Enter 0-7.")
                continue
            try:
                action(conn)
            except (KeyboardInterrupt, EOFError):
                raise
            except PlayArenaError as exc:          # safety net for business errors
                print(f"[Business rule] {exc}")
            except sqlite3.Error as exc:
                print(f"[Database error] {exc}")
            except Exception as exc:               # last-resort guard: never crash
                print(f"[Unexpected error] {type(exc).__name__}: {exc}")
    except KeyboardInterrupt:
        print("\nInterrupted (Ctrl+C). Goodbye!")
    except EOFError:
        print("\nEnd of input. Goodbye!")
    finally:
        conn.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
