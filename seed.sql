-- =====================================================================
-- PlayArena Sports Academy - sample data (ALL FICTIONAL)
-- Reference "today" for the scenario: 2026-12-17
-- Designed so every query in queries.sql returns something interesting:
--   * batch 2 (Football) ended 2026-11-30 but is still 'Open'  -> query 3 closes it
--   * batch 5 (Tennis) has zero enrollments                     -> query 9 (LEFT JOIN)
--   * enrollments 5 and 14 are 'Cancelled' with no payments     -> query 4 (DELETE)
--   * several partial payments                                  -> query 10 (balance due)
--   * coach S. Priya earns < 10,000, others > 10,000            -> query 6 (HAVING)
--   * batch 6 (Cricket Evening, capacity 5) is already 'Full'
--   * batch 4 (Swimming) already 'Closed'
-- =====================================================================
PRAGMA foreign_keys = ON;

-- ---------------- sports (5) ----------------
INSERT INTO sport (sport_id, name, description) VALUES
 (1, 'Cricket',   'Batting, bowling and fielding drills'),
 (2, 'Football',  'Ball control, passing and match play'),
 (3, 'Badminton', 'Singles and doubles technique'),
 (4, 'Swimming',  'Learn-to-swim and stroke correction'),
 (5, 'Tennis',    'Groundstrokes, serve and volley');

-- ---------------- coaches (4) ----------------
INSERT INTO coach (coach_id, name, email, phone, specialization) VALUES
 (1, 'R. Mohan',   'r.mohan@example.com',   '9840000001', 'Cricket'),
 (2, 'S. Priya',   's.priya@example.com',   '9840000002', 'Badminton'),
 (3, 'A. Joseph',  'a.joseph@example.com',  '9840000003', 'Football'),
 (4, 'K. Lakshmi', 'k.lakshmi@example.com', '9840000004', 'Swimming & Tennis');

-- ---------------- batches (6) ----------------
INSERT INTO batch (batch_id, sport_id, coach_id, batch_name, timing, start_date, end_date, capacity, fee, status) VALUES
 (1, 1, 1, 'Cricket Morning',   'Mon-Fri 06:00-07:30', '2026-06-01', '2027-05-31', 20, 6000, 'Open'),
 (2, 2, 3, 'Football Evening',  'Mon-Fri 17:00-18:30', '2026-01-05', '2026-11-30', 25, 5000, 'Open'),
 (3, 3, 2, 'Badminton Weekend', 'Sat-Sun 07:00-09:00', '2026-07-01', '2027-06-30', 10, 4500, 'Open'),
 (4, 4, 4, 'Swimming Kids',     'Mon-Wed 16:00-17:00', '2026-04-01', '2026-09-30',  8, 7000, 'Closed'),
 (5, 5, 4, 'Tennis Evening',    'Tue-Thu 18:00-19:30', '2027-01-11', '2027-06-30',  6, 8000, 'Open'),
 (6, 1, 1, 'Cricket Evening',   'Mon-Fri 17:30-19:00', '2026-08-03', '2027-03-31',  5, 6500, 'Full');

-- ---------------- students (15) ----------------
-- Minors (under 18 on 2026-12-17) all have an emergency contact.
INSERT INTO student (student_id, name, email, phone, date_of_birth, city, emergency_contact_name, emergency_contact_phone) VALUES
 ( 1, 'Arjun K',   'arjun.k@example.com',   '9876500001', '2008-03-14', 'Chennai',    NULL,         NULL),
 ( 2, 'Meera S',   'meera.s@example.com',   '9876500002', '2012-07-22', 'Coimbatore', 'S. Lalitha', '9876511002'),
 ( 3, 'Kavin R',   'kavin.r@example.com',   '9876500003', '2014-11-05', 'Chennai',    'R. Rajesh',  '9876511003'),
 ( 4, 'Divya N',   'divya.n@example.com',   '9876500004', '2001-01-30', 'Madurai',    NULL,         NULL),
 ( 5, 'Rahul V',   'rahul.v@example.com',   '9876500005', '1998-09-12', 'Bengaluru',  NULL,         NULL),
 ( 6, 'Sneha P',   'sneha.p@example.com',   '9876500006', '2010-05-18', 'Chennai',    'P. Ganesh',  '9876511006'),
 ( 7, 'Karthik M', 'karthik.m@example.com', '9876500007', '2005-12-01', 'Trichy',     NULL,         NULL),
 ( 8, 'Priya D',   'priya.d@example.com',   '9876500008', '2016-02-29', 'Coimbatore', 'D. Suresh',  '9876511008'),
 ( 9, 'Vignesh T', 'vignesh.t@example.com', '9876500009', '1995-04-04', 'Chennai',    NULL,         NULL),
 (10, 'Ananya R',  'ananya.r@example.com',  '9876500010', '2018-08-08', 'Madurai',    'R. Kavitha', '9876511010'),
 (11, 'Harish B',  'harish.b@example.com',  '9876500011', '2003-06-15', 'Bengaluru',  NULL,         NULL),
 (12, 'Lakshmi G', 'lakshmi.g@example.com', '9876500012', '2009-10-10', 'Chennai',    'G. Mani',    '9876511012'),
 (13, 'Rohan J',   'rohan.j@example.com',   '9876500013', '2000-12-25', 'Coimbatore', NULL,         NULL),
 (14, 'Nithya K',  'nithya.k@example.com',  '9876500014', '2011-03-03', 'Trichy',     'K. Bala',    '9876511014'),
 (15, 'Aditya S',  'aditya.s@example.com',  '9876500015', '1990-07-07', 'Bengaluru',  NULL,         NULL);

-- ---------------- enrollments (20) ----------------
INSERT INTO enrollment (enrollment_id, student_id, batch_id, enrollment_date, status) VALUES
 -- Batch 1: Cricket Morning (fee 6000, cap 20)
 ( 1,  1, 1, '2026-06-01', 'Active'),
 ( 2,  2, 1, '2026-06-02', 'Active'),
 ( 3,  3, 1, '2026-06-05', 'Active'),
 ( 4,  4, 1, '2026-06-10', 'Active'),
 ( 5,  5, 1, '2026-06-12', 'Cancelled'),   -- cancelled, never paid
 -- Batch 6: Cricket Evening (fee 6500, cap 5) - FULL
 ( 6,  6, 6, '2026-08-03', 'Active'),
 ( 7,  7, 6, '2026-08-03', 'Active'),
 ( 8,  8, 6, '2026-08-04', 'Active'),
 ( 9,  9, 6, '2026-08-05', 'Active'),
 (10, 10, 6, '2026-08-07', 'Active'),
 -- Batch 2: Football Evening (fee 5000) - ended 2026-11-30
 (11,  1, 2, '2026-01-05', 'Active'),
 (12, 11, 2, '2026-01-06', 'Active'),
 (13, 12, 2, '2026-01-08', 'Active'),
 (14, 13, 2, '2026-01-10', 'Cancelled'),   -- cancelled, never paid
 -- Batch 3: Badminton Weekend (fee 4500, cap 10)
 (15,  2, 3, '2026-07-01', 'Active'),
 (16, 14, 3, '2026-07-04', 'Active'),
 (17, 15, 3, '2026-07-05', 'Active'),
 -- Batch 4: Swimming Kids (fee 7000) - closed
 (18,  3, 4, '2026-04-01', 'Completed'),
 (19,  4, 4, '2026-04-02', 'Completed'),
 (20, 11, 4, '2026-04-03', 'Completed');
 -- Batch 5: Tennis Evening - intentionally no enrollments

-- ---------------- payments (20) ----------------
INSERT INTO payment (payment_id, enrollment_id, amount, payment_date, mode) VALUES
 ( 1,  1, 3000, '2026-06-01', 'UPI'),
 ( 2,  1, 3000, '2026-09-01', 'UPI'),
 ( 3,  2, 6000, '2026-06-02', 'Card'),
 ( 4,  3, 3000, '2026-06-05', 'Cash'),    -- partial (balance 3000)
 ( 5,  4, 6000, '2026-06-10', 'UPI'),
 ( 6,  6, 6500, '2026-08-03', 'Card'),
 ( 7,  7, 3250, '2026-08-03', 'Cash'),
 ( 8,  7, 3250, '2026-10-03', 'Cash'),
 ( 9,  8, 6500, '2026-08-04', 'UPI'),
 (10,  9, 2000, '2026-08-05', 'UPI'),     -- partial (balance 4500)
 (11, 10, 6500, '2026-08-07', 'Card'),
 (12, 11, 5000, '2026-01-05', 'UPI'),
 (13, 12, 2500, '2026-01-06', 'Cash'),    -- partial (balance 2500)
 (14, 13, 5000, '2026-01-08', 'Card'),
 (15, 15, 4500, '2026-07-01', 'UPI'),
 (16, 16, 2000, '2026-07-04', 'Cash'),    -- partial (balance 2500)
 (17, 17, 1000, '2026-07-05', 'UPI'),     -- partial (balance 3500)
 (18, 18, 7000, '2026-04-01', 'Card'),
 (19, 19, 7000, '2026-04-02', 'UPI'),
 (20, 20, 3500, '2026-04-03', 'Cash');    -- partial (balance 3500)
