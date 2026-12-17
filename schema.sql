-- =====================================================================
-- PlayArena Sports Academy - Back-Office database schema (SQLite)
-- =====================================================================
-- Turn on foreign key enforcement. SQLite disables it by default, and
-- the setting is per connection, so app/db.py also runs this PRAGMA on
-- every connection it opens.
PRAGMA foreign_keys = ON;

-- Drop in reverse dependency order so the script can be re-run safely.
DROP TABLE IF EXISTS payment;
DROP TABLE IF EXISTS enrollment;
DROP TABLE IF EXISTS student;
DROP TABLE IF EXISTS batch;
DROP TABLE IF EXISTS coach;
DROP TABLE IF EXISTS sport;

-- ---------------------------------------------------------------------
-- sport: master list of sports offered (Cricket, Football, ...)
-- ---------------------------------------------------------------------
CREATE TABLE sport (
    sport_id    INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT    NOT NULL UNIQUE,
    description TEXT
);

-- ---------------------------------------------------------------------
-- coach: one coach can run many batches
-- ---------------------------------------------------------------------
CREATE TABLE coach (
    coach_id       INTEGER PRIMARY KEY AUTOINCREMENT,
    name           TEXT    NOT NULL,
    email          TEXT    NOT NULL UNIQUE,
    phone          TEXT    NOT NULL,
    specialization TEXT,
    CONSTRAINT chk_coach_phone
        CHECK (length(phone) = 10 AND phone NOT GLOB '*[^0-9]*')
);

-- ---------------------------------------------------------------------
-- batch: belongs to exactly ONE sport and ONE coach
--
-- ON DELETE RESTRICT on both FKs: a sport or coach that still has
-- batches must not disappear silently - that would orphan (or, with
-- CASCADE, wipe out) batches, enrollments and payment history. The
-- office must first reassign or close the batches explicitly.
-- ---------------------------------------------------------------------
CREATE TABLE batch (
    batch_id   INTEGER PRIMARY KEY AUTOINCREMENT,
    sport_id   INTEGER NOT NULL
               REFERENCES sport(sport_id) ON DELETE RESTRICT ON UPDATE CASCADE,
    coach_id   INTEGER NOT NULL
               REFERENCES coach(coach_id) ON DELETE RESTRICT ON UPDATE CASCADE,
    batch_name TEXT    NOT NULL,
    timing     TEXT    NOT NULL,                 -- e.g. 'Mon-Fri 06:00-07:30'
    start_date TEXT    NOT NULL,                 -- ISO YYYY-MM-DD
    end_date   TEXT    NOT NULL,                 -- ISO YYYY-MM-DD
    capacity   INTEGER NOT NULL,
    fee        REAL    NOT NULL,                 -- fixed fee per student
    status     TEXT    NOT NULL DEFAULT 'Open',
    CONSTRAINT chk_batch_capacity CHECK (capacity BETWEEN 5 AND 30),
    CONSTRAINT chk_batch_fee      CHECK (fee > 0),
    CONSTRAINT chk_batch_status   CHECK (status IN ('Open', 'Full', 'Closed')),
    CONSTRAINT chk_batch_dates    CHECK (end_date >= start_date)
);

-- ---------------------------------------------------------------------
-- student
-- Age (>= 5) and "under-18 needs an emergency contact" depend on
-- today's date. SQLite does not allow non-deterministic functions such
-- as date('now') inside CHECK constraints, so those two rules are
-- enforced in the Python layer (app/models.py -> Student). The table
-- still guarantees that an emergency contact is all-or-nothing and that
-- any phone stored is exactly 10 digits.
-- ---------------------------------------------------------------------
CREATE TABLE student (
    student_id              INTEGER PRIMARY KEY AUTOINCREMENT,
    name                    TEXT NOT NULL,
    email                   TEXT NOT NULL UNIQUE,
    phone                   TEXT NOT NULL,
    date_of_birth           TEXT NOT NULL,       -- ISO YYYY-MM-DD
    city                    TEXT NOT NULL,
    emergency_contact_name  TEXT,
    emergency_contact_phone TEXT,
    CONSTRAINT chk_student_phone
        CHECK (length(phone) = 10 AND phone NOT GLOB '*[^0-9]*'),
    CONSTRAINT chk_student_ec_phone
        CHECK (emergency_contact_phone IS NULL OR
               (length(emergency_contact_phone) = 10 AND
                emergency_contact_phone NOT GLOB '*[^0-9]*')),
    CONSTRAINT chk_student_ec_pair
        CHECK ((emergency_contact_name IS NULL) = (emergency_contact_phone IS NULL))
);

-- ---------------------------------------------------------------------
-- enrollment: junction table resolving Student M:N Batch
--
-- ON DELETE CASCADE on both FKs: an enrollment has no meaning without
-- its student or its batch. Deleting a student (menu option 4) removes
-- their enrollments automatically (and, via payment's cascade, their
-- payments).
-- UNIQUE(student_id, batch_id): a student can join a batch only once.
-- ---------------------------------------------------------------------
CREATE TABLE enrollment (
    enrollment_id   INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id      INTEGER NOT NULL
                    REFERENCES student(student_id) ON DELETE CASCADE,
    batch_id        INTEGER NOT NULL
                    REFERENCES batch(batch_id) ON DELETE CASCADE,
    enrollment_date TEXT    NOT NULL DEFAULT CURRENT_DATE,
    status          TEXT    NOT NULL DEFAULT 'Active',
    CONSTRAINT uq_enrollment_student_batch UNIQUE (student_id, batch_id),
    CONSTRAINT chk_enrollment_status
        CHECK (status IN ('Active', 'Cancelled', 'Completed'))
);

-- ---------------------------------------------------------------------
-- payment: one enrollment has one or more payments (instalments)
--
-- ON DELETE CASCADE: a payment always belongs to exactly one
-- enrollment; when the enrollment is removed its instalments go too.
-- ---------------------------------------------------------------------
CREATE TABLE payment (
    payment_id    INTEGER PRIMARY KEY AUTOINCREMENT,
    enrollment_id INTEGER NOT NULL
                  REFERENCES enrollment(enrollment_id) ON DELETE CASCADE,
    amount        REAL    NOT NULL,
    payment_date  TEXT    NOT NULL DEFAULT CURRENT_DATE,
    mode          TEXT    NOT NULL,
    CONSTRAINT chk_payment_amount CHECK (amount > 0),
    CONSTRAINT chk_payment_mode   CHECK (mode IN ('Cash', 'UPI', 'Card'))
);

-- Helpful indexes for the FK columns used in joins.
CREATE INDEX idx_batch_sport       ON batch(sport_id);
CREATE INDEX idx_batch_coach       ON batch(coach_id);
CREATE INDEX idx_enrollment_batch  ON enrollment(batch_id);
CREATE INDEX idx_payment_enrollment ON payment(enrollment_id);

-- =====================================================================
-- CONSTRAINT DEMO - DELIBERATELY FAILING INSERT (kept commented out so
-- this script runs cleanly). Capacity 40 violates chk_batch_capacity.
-- Run it with:  python run_queries.py --constraint-demo
-- Output captured in docs/sample_output/constraint_demo.txt :
--   sqlite3.IntegrityError: CHECK constraint failed: chk_batch_capacity
-- =====================================================================
-- DEMO-START
-- INSERT INTO batch (sport_id, coach_id, batch_name, timing, start_date, end_date, capacity, fee)
-- VALUES (1, 1, 'Cricket Mega Batch', 'Mon-Fri 06:00-08:00', '2027-01-04', '2027-06-30', 40, 6000);
-- DEMO-END
