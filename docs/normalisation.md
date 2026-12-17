# Normalisation: from the flat sheet to 3NF

PlayArena first kept everything in one spreadsheet. Below is that flat sheet (the
same people as in the seed data, all fictional). We take it through 1NF, 2NF
and 3NF, and note which rule each step fixes.

## 0. Un-normalised flat sheet (UNF)

| Student | Phones                 | Sport     | Batch / Timing                  | Coach     | Coach Phone | Fee  | Payments                         |
|---------|------------------------|-----------|---------------------------------|-----------|-------------|------|----------------------------------|
| Arjun K | 9876500001, 9876511001 | Cricket   | Cricket Morning, 06:00-07:30    | R. Mohan  | 9840000001  | 6000 | 01-Jun 3000 UPI; 01-Sep 3000 UPI |
| Arjun K | 9876500001, 9876511001 | Football  | Football Evening, 17:00-18:30   | A. Joseph | 9840000003  | 5000 | 05-Jan 5000 UPI                  |
| Meera S | 9876500002             | Cricket   | Cricket Morning, 06:00-07:30    | R. Mohan  | 9840000001  | 6000 | 02-Jun 6000 Card                 |
| Meera S | 9876500002             | Badminton | Badminton Weekend, 07:00-09:00  | S. Priya  | 9840000002  | 4500 | 01-Jul 4500 UPI                  |
| Kavin R | 9876500003             | Cricket   | Cricket Morning, 06:00-07:30    | R. Mohan  | 9840000001  | 6000 | 05-Jun 3000 Cash                 |

Problems:
* **Update anomaly**: R. Mohan's phone is stored on 3 rows. Change it on one row and the sheet contradicts itself.
* **Insert anomaly**: a new Tennis batch can't be recorded until a student joins it.
* **Delete anomaly**: delete Kavin R's only row and we also lose the fact that he paid Rs.3000.
* "Phones" and "Payments" hold several values in one cell, so you can't search or total them reliably.

## 1. First Normal Form (1NF)

**Rule broken:** every cell must hold one atomic value, with no repeating groups.
`Phones` holds a list. `Payments` is a repeating group (date, amount, mode, repeated). `Batch / Timing` packs two facts into one cell.

**Fix:** split the multi-valued cells into their own rows and tables, and give each table a key.

**Student_Phone** (PK = student_name + phone)

| Student | Phone      |
|---------|------------|
| Arjun K | 9876500001 |
| Arjun K | 9876511001 |
| Meera S | 9876500002 |
| Kavin R | 9876500003 |

**Enrollment_1NF** (PK = student + batch)

| Student | Batch             | Timing      | Sport     | Coach     | Coach Phone | Fee  |
|---------|-------------------|-------------|-----------|-----------|-------------|------|
| Arjun K | Cricket Morning   | 06:00-07:30 | Cricket   | R. Mohan  | 9840000001  | 6000 |
| Arjun K | Football Evening  | 17:00-18:30 | Football  | A. Joseph | 9840000003  | 5000 |
| Meera S | Cricket Morning   | 06:00-07:30 | Cricket   | R. Mohan  | 9840000001  | 6000 |
| Meera S | Badminton Weekend | 07:00-09:00 | Badminton | S. Priya  | 9840000002  | 4500 |
| Kavin R | Cricket Morning   | 06:00-07:30 | Cricket   | R. Mohan  | 9840000001  | 6000 |

**Payment_1NF** (PK = student + batch + payment_date)

| Student | Batch             | Date       | Amount | Mode |
|---------|-------------------|------------|--------|------|
| Arjun K | Cricket Morning   | 2026-06-01 | 3000   | UPI  |
| Arjun K | Cricket Morning   | 2026-09-01 | 3000   | UPI  |
| Arjun K | Football Evening  | 2026-01-05 | 5000   | UPI  |
| Meera S | Cricket Morning   | 2026-06-02 | 6000   | Card |
| Meera S | Badminton Weekend | 2026-07-01 | 4500   | UPI  |
| Kavin R | Cricket Morning   | 2026-06-05 | 3000   | Cash |

Every cell is now atomic, but there is still a lot of duplication.

## 2. Second Normal Form (2NF)

**Rule broken:** a non-key column must depend on the *whole* composite key, not just part of it (no partial dependencies).
In `Enrollment_1NF` the key is (Student, Batch). But `Timing`, `Sport`, `Coach`, `Coach Phone` and `Fee` depend on **Batch alone**: Cricket Morning always costs 6000, whoever enrolls. So they repeat for every student in the batch.

**Fix:** move the batch-only columns to a `Batch` table. Give each entity a surrogate key (`student_id`, `batch_id`). The junction table then keeps only what depends on the full key (enrollment date, status).

**Student** (PK student_id)

| student_id | name    | email               | city       |
|-----------:|---------|---------------------|------------|
| 1          | Arjun K | arjun.k@example.com | Chennai    |
| 2          | Meera S | meera.s@example.com | Coimbatore |
| 3          | Kavin R | kavin.r@example.com | Chennai    |

**Batch_2NF** (PK batch_id)

| batch_id | batch_name        | timing      | sport     | coach     | coach_phone | fee  |
|---------:|-------------------|-------------|-----------|-----------|-------------|------|
| 1        | Cricket Morning   | 06:00-07:30 | Cricket   | R. Mohan  | 9840000001  | 6000 |
| 2        | Football Evening  | 17:00-18:30 | Football  | A. Joseph | 9840000003  | 5000 |
| 3        | Badminton Weekend | 07:00-09:00 | Badminton | S. Priya  | 9840000002  | 4500 |

**Enrollment** (PK enrollment_id, UNIQUE(student_id, batch_id))

| enrollment_id | student_id | batch_id | enrollment_date | status |
|--------------:|-----------:|---------:|-----------------|--------|
| 1             | 1          | 1        | 2026-06-01      | Active |
| 2             | 2          | 1        | 2026-06-02      | Active |
| 3             | 3          | 1        | 2026-06-05      | Active |
| 11            | 1          | 2        | 2026-01-05      | Active |
| 15            | 2          | 3        | 2026-07-01      | Active |

**Payment** (PK payment_id, FK enrollment_id): `amount`, `payment_date` and `mode` depend on the single payment, so the payment table points at the enrollment.

| payment_id | enrollment_id | amount | payment_date | mode |
|-----------:|--------------:|-------:|--------------|------|
| 1          | 1             | 3000   | 2026-06-01   | UPI  |
| 2          | 1             | 3000   | 2026-09-01   | UPI  |
| 3          | 2             | 6000   | 2026-06-02   | Card |
| 4          | 3             | 3000   | 2026-06-05   | Cash |

`Student_Phone (student_id, phone)` stays as it is, keyed by student_id now.

## 3. Third Normal Form (3NF)

**Rule broken:** a non-key column must not depend on another non-key column (no transitive dependencies).
In `Batch_2NF`: `batch_id -> coach -> coach_phone`. The coach's phone depends on the **coach**, not on the batch. R. Mohan runs two batches, so his phone would still be stored twice. In the same way, `batch_id -> sport -> sport description` means sport facts belong to the sport.

**Fix:** pull out `Coach` and `Sport` tables. `Batch` keeps only foreign keys to them.

**Sport** (PK sport_id)

| sport_id | name      |
|---------:|-----------|
| 1        | Cricket   |
| 2        | Football  |
| 3        | Badminton |

**Coach** (PK coach_id)

| coach_id | name      | phone      | email                |
|---------:|-----------|------------|----------------------|
| 1        | R. Mohan  | 9840000001 | r.mohan@example.com  |
| 2        | S. Priya  | 9840000002 | s.priya@example.com  |
| 3        | A. Joseph | 9840000003 | a.joseph@example.com |

**Batch** (PK batch_id, FK sport_id, FK coach_id)

| batch_id | sport_id | coach_id | batch_name        | timing      | fee  | capacity | status |
|---------:|---------:|---------:|-------------------|-------------|------|---------:|--------|
| 1        | 1        | 1        | Cricket Morning   | 06:00-07:30 | 6000 | 20       | Open   |
| 2        | 2        | 3        | Football Evening  | 17:00-18:30 | 5000 | 25       | Open   |
| 3        | 3        | 2        | Badminton Weekend | 07:00-09:00 | 4500 | 10       | Open   |

`Student`, `Enrollment` and `Payment` were already in 3NF.

### Final 3NF schema (as implemented in `schema.sql`)

* `sport(sport_id PK, name UNIQUE, description)`
* `coach(coach_id PK, name, email UNIQUE, phone, specialization)`
* `batch(batch_id PK, sport_id FK, coach_id FK, batch_name, timing, start_date, end_date, capacity, fee, status)`
* `student(student_id PK, name, email UNIQUE, phone, date_of_birth, city, emergency_contact_name, emergency_contact_phone)`
* `enrollment(enrollment_id PK, student_id FK, batch_id FK, enrollment_date, status, UNIQUE(student_id, batch_id))`
* `payment(payment_id PK, enrollment_id FK, amount, payment_date, mode)`

**Simplification:** the app stores one main phone and one emergency-contact phone per student, so `Student_Phone` was folded back into `student` as two single-valued columns. Each column holds one 10-digit value, so 1NF still holds. If a student ever needs any number of phones, the separate `student_phone(student_id FK, phone, PRIMARY KEY(student_id, phone))` table from step 1 is the way to add it.

**Derived values are not stored:** *Balance Due = Fee - Total Paid* is calculated in a query (`queries.sql` Query 10). Storing it would add a transitive dependency on the payment rows, and it could drift out of date.
