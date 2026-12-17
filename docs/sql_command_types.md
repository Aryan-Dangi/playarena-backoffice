# SQL command types used in this project

| Statement | Category | Where it is used |
|-----------|----------|------------------|
| `CREATE TABLE`, `CREATE INDEX`, `DROP TABLE` | **DDL** - Data Definition Language (defines or changes structure) | `schema.sql` |
| `PRAGMA foreign_keys = ON` | SQLite-specific configuration command. It is not part of standard SQL; it changes connection behaviour, so it is closest to DDL/administration | `schema.sql`, `seed.sql`, every connection in `app/db.py` |
| `INSERT` | **DML** - Data Manipulation Language (changes rows) | `seed.sql`; Add Student, Enroll, Record Payment |
| `UPDATE` | **DML** | `queries.sql` Q3; Update Phone; batch set to 'Full' |
| `DELETE` | **DML** | `queries.sql` Q4; Delete Student |
| `SELECT` | **DQL** - Data Query Language (reads rows; some books group it under DML) | `queries.sql` Q1, Q2, Q5-Q10; all views and reports |
| `BEGIN` / `COMMIT` / `ROLLBACK` | **TCL** - Transaction Control Language | `app/db.py::enroll_student` (enrollment + first payment as one unit) |
| `GRANT` / `REVOKE` | **DCL** - Data Control Language (permissions) | not supported by SQLite (a file-based DB has no users); examples below for a server DB |

### Why SQLite has no GRANT/REVOKE
SQLite is an embedded, file-based database. Anyone who can open the `.db` file can do anything to it, so access control happens at the operating-system/file level and in the application. A server database such as PostgreSQL has its own users and roles, and controls their access with DCL.

## DCL examples (PostgreSQL style)

```sql
-- Roles for the academy
CREATE ROLE reports_user LOGIN PASSWORD '********';   -- placeholder, never commit real passwords
CREATE ROLE front_desk   LOGIN PASSWORD '********';

-- 1) reports_user: read-only access to every table
GRANT USAGE ON SCHEMA public TO reports_user;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO reports_user;
-- keep it read-only for tables created later as well
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT ON TABLES TO reports_user;

-- 2) front_desk: register students, enroll them and take payments
GRANT USAGE ON SCHEMA public TO front_desk;
GRANT SELECT ON sport, coach, batch TO front_desk;                         -- needs to look up batches
GRANT SELECT, INSERT, UPDATE ON student, enrollment, payment TO front_desk;
GRANT USAGE ON ALL SEQUENCES IN SCHEMA public TO front_desk;               -- for SERIAL / identity ids
GRANT UPDATE (status) ON batch TO front_desk;                              -- may mark a batch Full

-- 3) payments are financial records: nobody at the front desk may delete them
REVOKE DELETE ON payment FROM front_desk;
REVOKE DELETE ON payment FROM PUBLIC;
```

What each statement does:
* `GRANT SELECT ON ALL TABLES ... TO reports_user` lets the reporting/dashboard account read everything. It has no INSERT/UPDATE/DELETE, so a bug or a stolen password in the reporting tool can't change data.
* `ALTER DEFAULT PRIVILEGES` also applies the read-only grant to tables created later.
* `front_desk` gets only what its job needs (*least privilege*): it can add and edit students, enrollments and payments, and read sports, coaches and batches. It can change only the `status` column of `batch`, and it can't create or drop tables.
* `REVOKE DELETE ON payment` makes sure payment history can't be removed by front-desk staff. A refund or correction is recorded as a new row, which keeps an audit trail. (Our `front_desk` role was never granted DELETE, so the REVOKE is a safety net. It also removes any DELETE privilege that might have come through `PUBLIC`.)
