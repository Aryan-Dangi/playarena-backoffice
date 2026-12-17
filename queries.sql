-- =====================================================================
-- PlayArena Sports Academy - assessment queries
-- Run all of them with:   python run_queries.py
-- (builds a fresh in-memory copy from schema.sql + seed.sql, so the
--  UPDATE/DELETE below never damage playarena.db; add --db to run
--  against playarena.db instead)
-- =====================================================================

-- ---------------------------------------------------------------------
-- Query 1: Students enrolled in Cricket, ordered by name
-- ---------------------------------------------------------------------
SELECT DISTINCT st.student_id, st.name, b.batch_name, e.status
FROM student st
JOIN enrollment e ON e.student_id = st.student_id
JOIN batch b      ON b.batch_id   = e.batch_id
JOIN sport sp     ON sp.sport_id  = b.sport_id
WHERE sp.name = 'Cricket'
  AND e.status <> 'Cancelled'
ORDER BY st.name;

-- ---------------------------------------------------------------------
-- Query 2: Distinct cities our students come from
-- ---------------------------------------------------------------------
SELECT DISTINCT city
FROM student
ORDER BY city;

-- ---------------------------------------------------------------------
-- Query 3: Close every batch whose end date has passed
-- ---------------------------------------------------------------------
UPDATE batch
SET status = 'Closed'
WHERE end_date < date('now')
  AND status <> 'Closed';

-- ---------------------------------------------------------------------
-- Query 4: Delete cancelled enrollments that never received a payment
-- ---------------------------------------------------------------------
DELETE FROM enrollment
WHERE status = 'Cancelled'
  AND NOT EXISTS (SELECT 1 FROM payment p
                  WHERE p.enrollment_id = enrollment.enrollment_id);

-- ---------------------------------------------------------------------
-- Query 5: Number of active students per sport (COUNT + GROUP BY)
-- LEFT JOINs keep sports with zero active students (e.g. Tennis).
-- ---------------------------------------------------------------------
SELECT sp.name AS sport,
       COUNT(DISTINCT e.student_id) AS active_students
FROM sport sp
LEFT JOIN batch b      ON b.sport_id = sp.sport_id
LEFT JOIN enrollment e ON e.batch_id = b.batch_id AND e.status = 'Active'
GROUP BY sp.sport_id, sp.name
ORDER BY active_students DESC, sport;

-- ---------------------------------------------------------------------
-- Query 6: Revenue collected per coach, only coaches above 10,000 (HAVING)
-- ---------------------------------------------------------------------
SELECT c.name AS coach,
       SUM(p.amount) AS revenue
FROM coach c
JOIN batch b      ON b.coach_id      = c.coach_id
JOIN enrollment e ON e.batch_id      = b.batch_id
JOIN payment p    ON p.enrollment_id = e.enrollment_id
GROUP BY c.coach_id, c.name
HAVING SUM(p.amount) > 10000
ORDER BY revenue DESC;

-- ---------------------------------------------------------------------
-- Query 7: Average, minimum and maximum batch fee per sport
-- ---------------------------------------------------------------------
SELECT sp.name AS sport,
       ROUND(AVG(b.fee), 2) AS avg_fee,
       MIN(b.fee)           AS min_fee,
       MAX(b.fee)           AS max_fee
FROM sport sp
JOIN batch b ON b.sport_id = sp.sport_id
GROUP BY sp.sport_id, sp.name
ORDER BY sport;

-- ---------------------------------------------------------------------
-- Query 8: INNER JOIN - student, sport, coach and timing for active enrollments
-- ---------------------------------------------------------------------
SELECT st.name AS student, sp.name AS sport, c.name AS coach,
       b.batch_name, b.timing
FROM enrollment e
INNER JOIN student st ON st.student_id = e.student_id
INNER JOIN batch b    ON b.batch_id    = e.batch_id
INNER JOIN sport sp   ON sp.sport_id   = b.sport_id
INNER JOIN coach c    ON c.coach_id    = b.coach_id
WHERE e.status = 'Active'
ORDER BY sport, student;

-- ---------------------------------------------------------------------
-- Query 9: LEFT JOIN - batches with no enrollments at all
-- ---------------------------------------------------------------------
SELECT b.batch_id, b.batch_name, b.timing, b.status
FROM batch b
LEFT JOIN enrollment e ON e.batch_id = b.batch_id
WHERE e.enrollment_id IS NULL;

-- ---------------------------------------------------------------------
-- Query 10: Students with balance due > 0 (fee, total paid, balance)
-- ---------------------------------------------------------------------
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

-- =====================================================================
-- Extra report queries reused by the Python app (Reports menu)
-- =====================================================================

-- ---------------------------------------------------------------------
-- Report A: Revenue collected per sport
-- ---------------------------------------------------------------------
SELECT sp.name AS sport,
       COALESCE(SUM(p.amount), 0) AS revenue
FROM sport sp
LEFT JOIN batch b      ON b.sport_id      = sp.sport_id
LEFT JOIN enrollment e ON e.batch_id      = b.batch_id
LEFT JOIN payment p    ON p.enrollment_id = e.enrollment_id
GROUP BY sp.sport_id, sp.name
ORDER BY revenue DESC, sport;

-- ---------------------------------------------------------------------
-- Report B: Batch occupancy (non-cancelled enrollments vs capacity)
-- ---------------------------------------------------------------------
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
