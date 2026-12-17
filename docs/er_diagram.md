# ER Diagram

```mermaid
erDiagram
    SPORT ||--o{ BATCH : "offers"
    COACH ||--o{ BATCH : "runs"
    BATCH ||--o{ ENROLLMENT : "has"
    STUDENT ||--o{ ENROLLMENT : "makes"
    ENROLLMENT ||--o{ PAYMENT : "paid by"

    SPORT {
        INTEGER sport_id PK
        TEXT name UK "NOT NULL"
        TEXT description
    }
    COACH {
        INTEGER coach_id PK
        TEXT name "NOT NULL"
        TEXT email UK
        TEXT phone "CHECK 10 digits"
        TEXT specialization
    }
    BATCH {
        INTEGER batch_id PK
        INTEGER sport_id FK "RESTRICT"
        INTEGER coach_id FK "RESTRICT"
        TEXT batch_name
        TEXT timing
        TEXT start_date
        TEXT end_date
        INTEGER capacity "CHECK 5-30"
        REAL fee "CHECK > 0"
        TEXT status "Open/Full/Closed"
    }
    STUDENT {
        INTEGER student_id PK
        TEXT name
        TEXT email UK
        TEXT phone "CHECK 10 digits"
        TEXT date_of_birth
        TEXT city
        TEXT emergency_contact_name
        TEXT emergency_contact_phone
    }
    ENROLLMENT {
        INTEGER enrollment_id PK
        INTEGER student_id FK "CASCADE"
        INTEGER batch_id FK "CASCADE"
        TEXT enrollment_date "DEFAULT CURRENT_DATE"
        TEXT status "DEFAULT Active"
    }
    PAYMENT {
        INTEGER payment_id PK
        INTEGER enrollment_id FK "CASCADE"
        REAL amount "CHECK > 0"
        TEXT payment_date
        TEXT mode "Cash/UPI/Card"
    }
```

## Cardinalities

| Relationship         | Cardinality | Implemented by |
|----------------------|-------------|----------------|
| Sport - Batch        | 1 : N (a sport has zero or more batches; a batch has exactly one sport) | `batch.sport_id NOT NULL FK`, ON DELETE RESTRICT |
| Coach - Batch        | 1 : N | `batch.coach_id NOT NULL FK`, ON DELETE RESTRICT |
| Student - Batch      | M : N | resolved by the `enrollment` junction table |
| Student - Enrollment | 1 : N | `enrollment.student_id FK`, ON DELETE CASCADE |
| Batch - Enrollment   | 1 : N | `enrollment.batch_id FK`, ON DELETE CASCADE |
| Enrollment - Payment | 1 : N (an enrollment can have one or more instalments) | `payment.enrollment_id FK`, ON DELETE CASCADE |

## How the M:N Student-Batch relationship is resolved

A student can join many batches (for example Arjun K plays Cricket and Football), and a batch has many students. A relational table can't hold "a list of batches" in one column, so the relationship becomes its own table, **enrollment**:

* each row is one student in one batch (`student_id` FK + `batch_id` FK);
* `UNIQUE(student_id, batch_id)` stops the same student joining the same batch twice;
* facts about the *relationship itself* (enrollment date, status, and the payments) live here, not on student or batch.

## Mapping to Salesforce

In Salesforce the same model is built with a **junction object `Enrollment__c`**. It has **two Master-Detail fields**, `Student__c` and `Batch__c`. This matches the two `ON DELETE CASCADE` foreign keys: deleting a master (Student or Batch) deletes its Enrollment records. The junction also gets its sharing settings from its masters, and roll-up summaries (for example the enrolled count on a Batch) are available.

**Payment__c is different.** A junction object can't be the master in another master-detail relationship: Salesforce only allows a limited depth of master-detail chains, and junction objects have that extra restriction. So `Payment__c` uses a **Lookup** field to `Enrollment__c`. Cascade delete and roll-ups (Total Paid) are then not automatic, and need to be handled with a Flow/trigger or a configured lookup deletion option.

In SQL there is no such limit. `payment.enrollment_id` is a normal foreign key with `ON DELETE CASCADE`, and Total Paid is a `SUM()` in a query.

| Concept                 | SQLite (this project)                         | Salesforce                                 |
|-------------------------|-----------------------------------------------|--------------------------------------------|
| Student, Batch          | tables `student`, `batch`                     | custom objects `Student__c`, `Batch__c`    |
| M:N resolution          | `enrollment` table with 2 FKs (CASCADE)       | junction `Enrollment__c` with 2 Master-Detail fields |
| Duplicate prevention    | `UNIQUE(student_id, batch_id)`                | duplicate rule / validation on a unique key field |
| Payment -> Enrollment   | FK `ON DELETE CASCADE`                        | Lookup (junction can't be a master)        |
| Total paid / balance    | `SUM(amount)`, `fee - SUM(amount)` in SQL     | Flow/trigger-maintained field or report    |
