"""Database access layer for PlayArena (SQLite, standard library only).

Rules followed throughout this module:
  * every connection uses row_factory = sqlite3.Row and runs
    PRAGMA foreign_keys = ON;
  * EVERY value reaches SQL through ? placeholders - never by string
    formatting - so user input can not inject SQL.
"""

import os
import sqlite3
from datetime import date, datetime

from app.exceptions import BatchFullError, DuplicateEnrollmentError
from app.models import (PAYMENT_MODES, Batch, Coach, Enrollment, Payment,
                        Student)

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.path.join(BASE_DIR, "playarena.db")
SCHEMA_PATH = os.path.join(BASE_DIR, "schema.sql")
SEED_PATH = os.path.join(BASE_DIR, "seed.sql")


# =====================================================================
# Connection / initialisation
# =====================================================================
def get_connection(db_path=None):
    """Open a connection in autocommit mode (isolation_level=None).

    Autocommit means each single statement is committed on its own, and
    multi-statement work (enrollment + first payment) uses an explicit
    BEGIN ... COMMIT / ROLLBACK that we control ourselves.
    """
    conn = sqlite3.connect(db_path or DB_PATH, isolation_level=None)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def _read_sql(path):
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def build_database(conn):
    """Run schema.sql then seed.sql on an open connection."""
    conn.executescript(_read_sql(SCHEMA_PATH))
    conn.executescript(_read_sql(SEED_PATH))
    conn.execute("PRAGMA foreign_keys = ON")


def init_db(reset=False, db_path=None):
    """Create + seed the database if missing (or always when reset=True).

    Returns True if the database was (re)built, False if it already existed.
    """
    path = db_path or DB_PATH
    if reset and os.path.exists(path):
        os.remove(path)
    if os.path.exists(path):
        return False
    conn = get_connection(path)
    try:
        build_database(conn)
    except Exception:
        conn.close()
        if os.path.exists(path):
            os.remove(path)        # don't leave a half-built database behind
        raise
    conn.close()
    return True


# =====================================================================
# Safe type-conversion helpers (raise ValueError with friendly text)
# =====================================================================
def parse_int(text, field="Value", min_value=None, max_value=None):
    try:
        value = int(str(text).strip())
    except (TypeError, ValueError):
        raise ValueError(f"{field} must be a whole number (got '{text}').") from None
    if min_value is not None and value < min_value:
        raise ValueError(f"{field} must be at least {min_value}.")
    if max_value is not None and value > max_value:
        raise ValueError(f"{field} must be at most {max_value}.")
    return value


def parse_float(text, field="Amount", min_value=None):
    try:
        value = float(str(text).strip().replace(",", ""))
    except (TypeError, ValueError):
        raise ValueError(f"{field} must be a number (got '{text}').") from None
    if value != value or value in (float("inf"), float("-inf")):
        raise ValueError(f"{field} must be a real number.")
    if min_value is not None and value < min_value:
        raise ValueError(f"{field} must be at least {min_value}.")
    return value


def parse_date(text, field="Date"):
    try:
        return datetime.strptime(str(text).strip(), "%Y-%m-%d").date()
    except (TypeError, ValueError):
        raise ValueError(f"{field} must be a real date in YYYY-MM-DD format (got '{text}').") from None


def parse_mode(text):
    """Accept 1/2/3 or Cash/UPI/Card in any letter case."""
    raw = str(text).strip()
    by_number = {str(i): m for i, m in enumerate(PAYMENT_MODES, start=1)}
    if raw in by_number:
        return by_number[raw]
    for mode in PAYMENT_MODES:
        if raw.lower() == mode.lower():
            return mode
    return raw   # passed through unchanged; the CHECK constraint will reject it


# =====================================================================
# SQL constants reused from queries.sql
# =====================================================================
# queries.sql -> Report A
SQL_REVENUE_BY_SPORT = """
SELECT sp.name AS sport,
       COALESCE(SUM(p.amount), 0) AS revenue
FROM sport sp
LEFT JOIN batch b      ON b.sport_id      = sp.sport_id
LEFT JOIN enrollment e ON e.batch_id      = b.batch_id
LEFT JOIN payment p    ON p.enrollment_id = e.enrollment_id
GROUP BY sp.sport_id, sp.name
ORDER BY revenue DESC, sport;
"""

# queries.sql -> Query 10
SQL_BALANCE_DUE = """
SELECT st.student_id, st.name AS student, b.batch_name,
       b.fee,
       COALESCE(SUM(p.amount), 0)         AS total_paid,
       b.fee - COALESCE(SUM(p.amount), 0) AS balance_due
FROM enrollment e
JOIN student st     ON st.student_id   = e.student_id
JOIN batch b        ON b.batch_id      = e.batch_id
LEFT JOIN payment p ON p.enrollment_id = e.enrollment_id
WHERE e.status <> 'Cancelled'
GROUP BY e.enrollment_id, st.student_id, st.name, b.batch_name, b.fee
HAVING b.fee - COALESCE(SUM(p.amount), 0) > 0
ORDER BY balance_due DESC, student;
"""

# queries.sql -> Report B
SQL_BATCH_OCCUPANCY = """
SELECT b.batch_id, b.batch_name, sp.name AS sport, c.name AS coach,
       b.capacity, b.status,
       COUNT(e.enrollment_id) AS enrolled,
       ROUND(100.0 * COUNT(e.enrollment_id) / b.capacity, 1) AS occupancy_pct
FROM batch b
JOIN sport sp ON sp.sport_id = b.sport_id
JOIN coach c  ON c.coach_id  = b.coach_id
LEFT JOIN enrollment e ON e.batch_id = b.batch_id AND e.status <> 'Cancelled'
GROUP BY b.batch_id, b.batch_name, sp.name, c.name, b.capacity, b.status
ORDER BY occupancy_pct DESC, b.batch_id;
"""

# Batch rows with sport/coach names and live enrolled count (non-cancelled).
SQL_BATCHES_FULL = """
SELECT b.*, sp.name AS sport_name, c.name AS coach_name,
       (SELECT COUNT(*) FROM enrollment e
         WHERE e.batch_id = b.batch_id AND e.status <> 'Cancelled') AS enrolled_count
FROM batch b
JOIN sport sp ON sp.sport_id = b.sport_id
JOIN coach c  ON c.coach_id  = b.coach_id
"""


# =====================================================================
# Loaders (list / dict / set)
# =====================================================================
def load_students(conn):
    """List of Student objects ordered by id."""
    rows = conn.execute("SELECT * FROM student ORDER BY student_id").fetchall()
    return [Student.from_row(r) for r in rows]


def load_coaches(conn):
    """List of Coach objects with batch count and revenue filled in."""
    rows = conn.execute("""
        SELECT c.*,
               (SELECT COUNT(*) FROM batch b WHERE b.coach_id = c.coach_id) AS batch_count,
               (SELECT COALESCE(SUM(p.amount), 0)
                  FROM batch b
                  JOIN enrollment e ON e.batch_id = b.batch_id
                  JOIN payment p    ON p.enrollment_id = e.enrollment_id
                 WHERE b.coach_id = c.coach_id) AS revenue
        FROM coach c ORDER BY c.coach_id""").fetchall()
    return [Coach.from_row(r) for r in rows]


def load_batches(conn):
    """Dict {batch_id: Batch} for fast lookup by id."""
    rows = conn.execute(SQL_BATCHES_FULL + " ORDER BY b.batch_id").fetchall()
    return {r["batch_id"]: Batch.from_row(r) for r in rows}


def load_enrollments(conn):
    """List of Enrollment objects."""
    rows = conn.execute("SELECT * FROM enrollment ORDER BY enrollment_id").fetchall()
    return [Enrollment.from_row(r) for r in rows]


def load_payments(conn):
    """List of Payment objects."""
    rows = conn.execute("SELECT * FROM payment ORDER BY payment_id").fetchall()
    return [Payment.from_row(r) for r in rows]


def load_sports(conn):
    """Set of unique sport names."""
    return {r["name"] for r in conn.execute("SELECT name FROM sport")}


def load_cities(conn):
    """Set of unique student cities."""
    return {r["city"] for r in conn.execute("SELECT city FROM student")}


# =====================================================================
# Student CRUD
# =====================================================================
def get_student(conn, student_id):
    row = conn.execute("SELECT * FROM student WHERE student_id = ?", (student_id,)).fetchone()
    return Student.from_row(row) if row else None


def add_student(conn, student):
    cur = conn.execute(
        """INSERT INTO student (name, email, phone, date_of_birth, city,
                                emergency_contact_name, emergency_contact_phone)
           VALUES (?, ?, ?, ?, ?, ?, ?)""",
        (student.name, student.email, student.phone, student.date_of_birth.isoformat(),
         student.city, student.emergency_contact_name, student.emergency_contact_phone))
    student.id = cur.lastrowid
    return student.id


def update_student_phone(conn, student_id, new_phone):
    cur = conn.execute("UPDATE student SET phone = ? WHERE student_id = ?",
                       (new_phone, student_id))
    return cur.rowcount


def count_student_children(conn, student_id):
    """(enrollments, payments) that will cascade if the student is deleted."""
    row = conn.execute(
        """SELECT COUNT(DISTINCT e.enrollment_id) AS enr, COUNT(p.payment_id) AS pay
           FROM enrollment e LEFT JOIN payment p ON p.enrollment_id = e.enrollment_id
           WHERE e.student_id = ?""", (student_id,)).fetchone()
    return row["enr"], row["pay"]


def delete_student(conn, student_id):
    cur = conn.execute("DELETE FROM student WHERE student_id = ?", (student_id,))
    return cur.rowcount


# =====================================================================
# Enrollment + payment
# =====================================================================
def get_batch(conn, batch_id):
    row = conn.execute(SQL_BATCHES_FULL + " WHERE b.batch_id = ?", (batch_id,)).fetchone()
    return Batch.from_row(row) if row else None


def enroll_student(conn, student_id, batch_id, first_amount, mode, log=print, today=None):
    """Enroll a student AND record the first payment in ONE transaction.

    Steps inside BEGIN IMMEDIATE ... COMMIT:
      1. check student and batch exist
      2. batch must be Open, not past its end date, and not at capacity
         -> BatchFullError
      3. student must not already be enrolled -> DuplicateEnrollmentError
      4. INSERT enrollment, 5. INSERT payment (CHECK constraints apply)
      6. if the batch is now at capacity -> status 'Full'
    Any exception -> ROLLBACK (nothing from steps 4-6 is kept) and re-raise.
    Returns (enrollment_id, payment_id, became_full).
    """
    today = today or date.today()
    conn.execute("BEGIN IMMEDIATE")
    log("BEGIN transaction")
    try:
        if get_student(conn, student_id) is None:
            raise ValueError(f"No student with id {student_id}.")
        batch = get_batch(conn, batch_id)
        if batch is None:
            raise ValueError(f"No batch with id {batch_id}.")
        if batch.status == "Closed" or batch.end_date < today:
            raise BatchFullError(f"Batch {batch_id} '{batch.batch_name}' is closed for enrollment.")
        if batch.status == "Full" or batch.is_full():
            raise BatchFullError(
                f"Batch {batch_id} '{batch.batch_name}' is full "
                f"({batch.enrolled_count}/{batch.capacity}).")
        dup = conn.execute("SELECT enrollment_id, status FROM enrollment "
                           "WHERE student_id = ? AND batch_id = ?",
                           (student_id, batch_id)).fetchone()
        if dup:
            raise DuplicateEnrollmentError(
                f"Student {student_id} already has enrollment {dup['enrollment_id']} "
                f"({dup['status']}) in batch {batch_id}.")

        cur = conn.execute("INSERT INTO enrollment (student_id, batch_id) VALUES (?, ?)",
                           (student_id, batch_id))
        enrollment_id = cur.lastrowid
        log(f"  inserted enrollment {enrollment_id}")

        if first_amount > batch.fee:
            raise ValueError(f"First payment Rs.{first_amount:,.2f} exceeds the batch fee "
                             f"Rs.{batch.fee:,.2f}.")
        cur = conn.execute("INSERT INTO payment (enrollment_id, amount, mode) VALUES (?, ?, ?)",
                           (enrollment_id, first_amount, mode))
        payment_id = cur.lastrowid
        log(f"  inserted payment {payment_id}")

        became_full = False
        if batch.enrolled_count + 1 >= batch.capacity:
            conn.execute("UPDATE batch SET status = 'Full' WHERE batch_id = ?", (batch_id,))
            became_full = True
            log(f"  batch {batch_id} reached capacity -> status set to 'Full'")
    except BaseException:
        conn.execute("ROLLBACK")
        log("ROLLBACK - no changes were saved")
        raise
    else:
        conn.execute("COMMIT")
        log("COMMIT - enrollment and payment saved")
        return enrollment_id, payment_id, became_full


def enrollment_balance(conn, enrollment_id):
    """Dict with fee/total_paid/balance for one enrollment, or None."""
    row = conn.execute(
        """SELECT e.enrollment_id, e.status, st.name AS student, b.batch_name, b.fee,
                  COALESCE(SUM(p.amount), 0) AS total_paid
           FROM enrollment e
           JOIN student st ON st.student_id = e.student_id
           JOIN batch b    ON b.batch_id    = e.batch_id
           LEFT JOIN payment p ON p.enrollment_id = e.enrollment_id
           WHERE e.enrollment_id = ?
           GROUP BY e.enrollment_id""", (enrollment_id,)).fetchone()
    if row is None:
        return None
    info = dict(row)
    info["balance"] = info["fee"] - info["total_paid"]
    return info


def record_payment(conn, enrollment_id, amount, mode):
    """Insert an instalment after checking the enrollment and balance."""
    info = enrollment_balance(conn, enrollment_id)
    if info is None:
        raise ValueError(f"No enrollment with id {enrollment_id}.")
    if info["status"] == "Cancelled":
        raise ValueError(f"Enrollment {enrollment_id} is cancelled; payments not accepted.")
    if info["balance"] <= 0:
        raise ValueError(f"Enrollment {enrollment_id} is already fully paid.")
    if amount > info["balance"]:
        raise ValueError(f"Amount Rs.{amount:,.2f} is more than the balance due "
                         f"Rs.{info['balance']:,.2f}.")
    cur = conn.execute("INSERT INTO payment (enrollment_id, amount, mode) VALUES (?, ?, ?)",
                       (enrollment_id, amount, mode))
    return cur.lastrowid, info["balance"] - amount


# =====================================================================
# Reusable reporting functions
# =====================================================================
def get_batch_summary(batch_id, conn=None):
    """Return a dict summarising one batch (or None if it does not exist)."""
    own = conn is None
    conn = conn or get_connection()
    try:
        batch = get_batch(conn, batch_id)
        if batch is None:
            return None
        paid = conn.execute(
            """SELECT COALESCE(SUM(p.amount), 0) FROM payment p
               JOIN enrollment e ON e.enrollment_id = p.enrollment_id
               WHERE e.batch_id = ?""", (batch_id,)).fetchone()[0]
        return {
            "batch_id": batch.batch_id,
            "batch_name": batch.batch_name,
            "sport": batch.sport_name,
            "coach": batch.coach_name,
            "timing": batch.timing,
            "status": batch.status,
            "capacity": batch.capacity,
            "enrolled": batch.enrolled_count,
            "occupancy_pct": batch.occupancy_percent(),
            "occupancy_class": batch.classify_occupancy(),
            "fee": batch.fee,
            "collected": paid,
            "expected": batch.fee * batch.enrolled_count,
        }
    finally:
        if own:
            conn.close()


def top_batches(n=5, conn=None):
    """List of the n batches with the most (non-cancelled) enrollments."""
    own = conn is None
    conn = conn or get_connection()
    try:
        rows = conn.execute(SQL_BATCH_OCCUPANCY).fetchall()
        ranked = sorted((dict(r) for r in rows),
                        key=lambda d: (-d["enrolled"], -d["occupancy_pct"], d["batch_id"]))
        return ranked[:max(0, n)]
    finally:
        if own:
            conn.close()


def revenue_by_sport(conn):
    return [dict(r) for r in conn.execute(SQL_REVENUE_BY_SPORT)]


def students_with_balance_due(conn):
    return [dict(r) for r in conn.execute(SQL_BALANCE_DUE)]


def batch_occupancy(conn):
    """Occupancy rows plus a 'level' key (Low/Medium/High)."""
    result = []
    for r in conn.execute(SQL_BATCH_OCCUPANCY):
        row = dict(r)
        pct = row["occupancy_pct"]
        if pct >= 80:
            row["level"] = "High"
        elif pct >= 40:
            row["level"] = "Medium"
        else:
            row["level"] = "Low"
        result.append(row)
    return result


def print_occupancy_summary(conn):
    """Print batches grouped into Low / Medium / High using loops + conditions."""
    groups = {"Low": [], "Medium": [], "High": []}
    for row in batch_occupancy(conn):
        groups[row["level"]].append(row)
    for level in ("High", "Medium", "Low"):
        print(f"  {level} occupancy ({len(groups[level])} batch(es)):")
        if not groups[level]:
            print("    - none")
        for row in groups[level]:
            print(f"    - B{row['batch_id']} {row['batch_name']:<18} {row['enrolled']:>2}/"
                  f"{row['capacity']:<2} {row['occupancy_pct']:>5}%  [{row['status']}]")
    return groups
