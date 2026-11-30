-- CS 480 D4: SHPE UIC Chapter Management Tool Queries (MySQL 8.0.16+)
-- Team: Fernando Lopez, Andres Popoca, Esteban Garcia Taquez, Haitian Zhu
-- Run on a clean server:
--   mysql < schema.sql
--   mysql < data.sql
--   mysql < queries.sql

USE shpe_cmt;
SET NAMES utf8mb4;

-- ============================================================================
-- Q1 (R7, R12, R13, R14) — CREATE VIEW + 3+ table JOIN
-- Create a reusable summary view of all events with their main organizer,
-- responsible board positions, and pillars; then list upcoming planned events
-- as of the Fall 2026 reference date 2026-11-29 (in D5, substitute CURDATE()).
-- ============================================================================
CREATE OR REPLACE VIEW v_event_summary AS
SELECT
  e.event_id,
  e.name AS event_name,
  e.event_date,
  e.location,
  e.planned_budget,
  e.status,
  e.final_cost,
  e.main_organizer_uin,
  CONCAT(m.first_name, ' ', m.last_name) AS main_organizer,
  m.phone AS organizer_phone,
  GROUP_CONCAT(DISTINCT bp.title ORDER BY bp.title SEPARATOR ', ') AS responsible_positions,
  GROUP_CONCAT(DISTINCT p.name ORDER BY p.name SEPARATOR ', ') AS pillars
FROM event e
JOIN member m
  ON m.uin = e.main_organizer_uin
LEFT JOIN event_position ep
  ON ep.event_id = e.event_id
LEFT JOIN board_position bp
  ON bp.position_id = ep.position_id
LEFT JOIN event_pillar epl
  ON epl.event_id = e.event_id
LEFT JOIN pillar p
  ON p.pillar_id = epl.pillar_id
GROUP BY
  e.event_id, e.name, e.event_date, e.location, e.planned_budget,
  e.status, e.final_cost, e.main_organizer_uin, m.first_name, m.last_name, m.phone;

SELECT
  event_id,
  event_name,
  event_date,
  location,
  planned_budget,
  main_organizer,
  responsible_positions,
  pillars
FROM v_event_summary
WHERE status = 'planned'
  AND event_date >= '2026-11-29'
ORDER BY event_date, event_id;


-- ============================================================================
-- Q2 (R20, R2) — Query using v_event_summary and member_email
-- Find all events past the Fall 2026 reference date (2026-11-29; in D5,
-- substitute CURDATE()) that have not been closed out yet, along with the main
-- organizer's contact emails and responsible board positions for follow-up.
-- ============================================================================
SELECT
  v.event_id,
  v.event_name,
  v.event_date,
  v.status,
  DATEDIFF('2026-11-29', v.event_date) AS days_past_event,
  v.main_organizer,
  v.organizer_phone,
  COALESCE(
    GROUP_CONCAT(me.email ORDER BY me.email SEPARATOR ', '),
    'None'
  ) AS organizer_emails,
  v.responsible_positions
FROM v_event_summary v
LEFT JOIN member_email me
  ON me.uin = v.main_organizer_uin
WHERE v.event_date < '2026-11-29'
  AND v.status <> 'closed out'
GROUP BY
  v.event_id, v.event_name, v.event_date, v.status,
  v.main_organizer, v.organizer_phone, v.responsible_positions
ORDER BY v.event_date, v.event_id;


-- ============================================================================
-- Q3 (R4, R14, R21) — OUTER JOIN keeping unmatched rows + 3-table JOIN
-- Count events held in the Fall 2026 chapter reporting window (2026-08-01
-- through 2026-12-31) for each pillar, retaining zero counts and flagging
-- pillars under two events.
-- ============================================================================
SELECT
  p.pillar_id,
  p.name AS pillar_name,
  COUNT(e.event_id) AS events_held,
  CASE WHEN COUNT(e.event_id) < 2 THEN 'Yes' ELSE 'No' END AS below_two
FROM pillar p
LEFT JOIN event_pillar ep
  ON ep.pillar_id = p.pillar_id
LEFT JOIN event e
  ON e.event_id = ep.event_id
  AND e.event_date BETWEEN '2026-08-01' AND '2026-12-31'
  AND e.status IN ('completed', 'closed out')
GROUP BY p.pillar_id, p.name
ORDER BY events_held ASC, p.pillar_id;


-- ============================================================================
-- Q4 (R6, R16, R22) — CTE + 3-table JOIN
-- Compare target vs. actual metric values on closed-out events and list every
-- missed target, showing the shortfall and percentage of target achieved.
-- ============================================================================
WITH metric_eval AS (
  SELECT
    e.event_id,
    e.name AS event_name,
    e.event_date,
    m.name AS metric_name,
    m.unit,
    em.target_value,
    em.actual_value,
    ROUND(em.target_value - em.actual_value, 2) AS shortfall,
    ROUND(100.0 * em.actual_value / NULLIF(em.target_value, 0), 1) AS pct_achieved
  FROM event e
  JOIN event_metric em
    ON em.event_id = e.event_id
  JOIN metric m
    ON m.metric_id = em.metric_id
  WHERE e.status = 'closed out'
    AND em.actual_value IS NOT NULL
)
SELECT
  event_id,
  event_name,
  event_date,
  metric_name,
  unit,
  target_value,
  actual_value,
  shortfall,
  pct_achieved
FROM metric_eval
WHERE actual_value < target_value
ORDER BY pct_achieved ASC, event_date DESC, event_id, metric_name;


-- ============================================================================
-- Q5 (R1, R7, R17, R23) — OUTER JOIN + CTE + 3-table JOIN + window functions (PARTITION BY)
-- Rank every member by check-ins in the Fall 2026 chapter reporting window
-- (2026-08-01 through 2026-12-31), including zero, and show the most recent
-- event each member attended across all recorded semesters.
-- ============================================================================
WITH member_attendance AS (
  SELECT
    c.uin,
    e.name AS event_name,
    e.event_date,
    SUM(CASE WHEN e.event_date BETWEEN '2026-08-01' AND '2026-12-31' THEN 1 ELSE 0 END) OVER (
      PARTITION BY c.uin
    ) AS fall_check_ins,
    ROW_NUMBER() OVER (
      PARTITION BY c.uin ORDER BY e.event_date DESC, e.event_id DESC
    ) AS recency_rank
  FROM check_in c
  JOIN event e ON e.event_id = c.event_id
)
SELECT
  RANK() OVER (ORDER BY COALESCE(a.fall_check_ins, 0) DESC) AS attendance_rank,
  m.uin,
  CONCAT(m.first_name, ' ', m.last_name) AS member_name,
  COALESCE(a.fall_check_ins, 0) AS fall_check_ins,
  a.event_name AS latest_event,
  a.event_date AS latest_event_date
FROM member m
LEFT JOIN member_attendance a
  ON a.uin = m.uin AND a.recency_rank = 1
ORDER BY attendance_rank, m.uin;


-- ============================================================================
-- Q6 (R3, R7, R12, R24) — 3-table JOIN + CTE + GROUP BY
-- Summarize budgets and costs for every board position. Compare final costs
-- with the approved budgets for those same closed-out events. List positions
-- with the biggest positive overrun first.
-- ============================================================================
WITH position_totals AS (
  SELECT
    bp.position_id,
    bp.title AS board_position,
    COUNT(e.final_cost) AS closed_events,
    COALESCE(SUM(e.planned_budget), 0.00) AS planned_all,
    SUM(CASE WHEN e.status = 'closed out' THEN e.planned_budget ELSE 0.00 END)
      AS planned_closed,
    COALESCE(SUM(e.final_cost), 0.00) AS final_cost
  FROM board_position bp
  LEFT JOIN event_position ep ON ep.position_id = bp.position_id
  LEFT JOIN event e ON e.event_id = ep.event_id
  GROUP BY bp.position_id, bp.title
)
SELECT
  position_id,
  board_position,
  closed_events,
  planned_all,
  planned_closed,
  final_cost,
  final_cost - planned_closed AS budget_variance,
  CASE
    WHEN closed_events = 0 THEN 'No closed events'
    WHEN final_cost > planned_closed THEN 'Over budget'
    ELSE 'Within budget'
  END AS budget_status
FROM position_totals
ORDER BY budget_variance DESC, position_id;


-- ============================================================================
-- Q7 (R1, R10, R19, R25) — 3-table JOIN + window aggregate (PARTITION BY)
-- For the selected National event, show all registrants, their attendance
-- and sponsorship, and the total sponsorship. List no-shows first.
-- ============================================================================
SELECT
  ne.national_event_id,
  ne.name AS national_event,
  ne.event_year,
  m.uin,
  CONCAT(m.first_name, ' ', m.last_name) AS member_name,
  CASE
    WHEN nr.uin IS NULL THEN 'No registrations'
    WHEN nr.attended = TRUE THEN 'Attended'
    ELSE 'Did not attend'
  END AS attendance,
  nr.sponsorship_amount,
  COALESCE(
    SUM(nr.sponsorship_amount) OVER (PARTITION BY ne.national_event_id),
    0.00
  ) AS total_sponsorship
FROM national_event ne
LEFT JOIN national_registration nr
  ON ne.national_event_id = nr.national_event_id
LEFT JOIN member m
  ON m.uin = nr.uin
WHERE ne.national_event_id = 4
ORDER BY nr.attended, nr.sponsorship_amount DESC, m.uin;


-- ============================================================================
-- Q8 (R9, R18) — 3-table JOIN + GROUP BY with HAVING
-- Find partner organizations that co-hosted at least 2 chapter events,
-- summarizing their event count, combined planned budgets, and agreements.
-- ============================================================================
SELECT
  o.org_id,
  o.name AS organization_name,
  o.org_type,
  COUNT(c.event_id) AS cohosted_events,
  SUM(e.planned_budget) AS combined_budget,
  GROUP_CONCAT(DISTINCT c.agreement ORDER BY c.agreement SEPARATOR '; ') AS agreements
FROM organization o
JOIN cohost c
  ON c.org_id = o.org_id
JOIN event e
  ON e.event_id = c.event_id
GROUP BY o.org_id, o.name, o.org_type
HAVING COUNT(c.event_id) >= 2
ORDER BY cohosted_events DESC, combined_budget DESC, o.org_id;


-- ============================================================================
-- Q9 (R5, R7, R15, R17) — CTE + Scalar Subquery + 3+ table JOIN
-- Find events whose check-in attendance exceeded the chapter-wide average
-- across all events with check-ins, along with the SMART objectives supported.
-- ============================================================================
WITH event_attendance AS (
  SELECT
    e.event_id,
    e.name AS event_name,
    e.event_date,
    COUNT(c.uin) AS check_ins
  FROM event e
  JOIN check_in c
    ON c.event_id = e.event_id
  GROUP BY e.event_id, e.name, e.event_date
)
SELECT
  ea.event_id,
  ea.event_name,
  ea.event_date,
  ea.check_ins,
  ROUND((SELECT AVG(check_ins) FROM event_attendance), 2) AS avg_check_ins,
  COALESCE(
    GROUP_CONCAT(DISTINCT CONCAT(so.code, ' (', so.goal_type, ')') ORDER BY so.code SEPARATOR ', '),
    'None'
  ) AS supported_objectives
FROM event_attendance ea
LEFT JOIN event_objective eo
  ON eo.event_id = ea.event_id
LEFT JOIN smart_objective so
  ON so.code = eo.code
WHERE ea.check_ins > (SELECT AVG(check_ins) FROM event_attendance)
GROUP BY ea.event_id, ea.event_name, ea.event_date, ea.check_ins
ORDER BY ea.check_ins DESC, ea.event_date DESC, ea.event_id;


-- ============================================================================
-- Q10 (R4, R7, R14) — Window Function with PARTITION BY #1 (ROW_NUMBER) + CTE
-- For each pillar, show the 2 events with the latest dates, including planned events.
-- ============================================================================
WITH ranked_pillar_events AS (
  SELECT
    p.pillar_id,
    p.name AS pillar_name,
    e.event_id,
    e.name AS event_name,
    e.event_date,
    e.status,
    ROW_NUMBER() OVER (
      PARTITION BY p.pillar_id
      ORDER BY e.event_date DESC, e.event_id DESC
    ) AS recency_rank
  FROM pillar p
  JOIN event_pillar ep
    ON ep.pillar_id = p.pillar_id
  JOIN event e
    ON e.event_id = ep.event_id
)
SELECT
  pillar_name,
  recency_rank,
  event_date,
  event_id,
  event_name,
  status
FROM ranked_pillar_events
WHERE recency_rank <= 2
ORDER BY pillar_id, recency_rank;


-- ============================================================================
-- Q11 (R3, R7, R12) — Window Function with PARTITION BY (DENSE_RANK +
-- running SUM OVER) + CTE + 3-table JOIN
-- For each position, show the two highest cost ranks, including ties, from
-- closed-out events with nonzero cost. Show spend accumulated as of each event.
-- ============================================================================
WITH position_spend AS (
  SELECT
    bp.position_id,
    bp.title AS board_position,
    e.event_id,
    e.name AS event_name,
    e.event_date,
    e.final_cost,
    DENSE_RANK() OVER (
      PARTITION BY bp.position_id
      ORDER BY e.final_cost DESC
    ) AS cost_rank,
    SUM(e.final_cost) OVER (
      PARTITION BY bp.position_id
      ORDER BY e.event_date ASC, e.event_id ASC
    ) AS cumulative_spend
  FROM board_position bp
  JOIN event_position ep
    ON ep.position_id = bp.position_id
  JOIN event e
    ON e.event_id = ep.event_id
  WHERE e.status = 'closed out'
    AND e.final_cost > 0
)
SELECT
  board_position,
  cost_rank,
  event_date,
  event_name,
  final_cost,
  cumulative_spend
FROM position_spend
WHERE cost_rank <= 2
ORDER BY board_position, cost_rank, event_date, event_id;


-- ============================================================================
-- Q12 (R1, R11, R17) — CTE + 3+ table JOIN + GROUP BY with HAVING
-- Find the most engaged members (13 or more event check-ins), showing their
-- check-in method split (SHPE App vs. Google Form) and any 2026-27 board role.
-- ============================================================================
WITH active_members AS (
  SELECT
    m.uin,
    CONCAT(m.first_name, ' ', m.last_name) AS member_name,
    COUNT(c.event_id) AS total_check_ins,
    SUM(CASE WHEN c.method = 'SHPE App' THEN 1 ELSE 0 END) AS shpe_app_count,
    SUM(CASE WHEN c.method = 'Google Form' THEN 1 ELSE 0 END) AS google_form_count
  FROM member m
  JOIN check_in c
    ON c.uin = m.uin
  GROUP BY m.uin, m.first_name, m.last_name
  HAVING COUNT(c.event_id) >= 13
)
SELECT
  am.uin,
  am.member_name,
  am.total_check_ins,
  am.shpe_app_count,
  am.google_form_count,
  COALESCE(
    GROUP_CONCAT(
      DISTINCT CONCAT(bp.title, ' (', ph.role, ')')
      ORDER BY ph.role, bp.title SEPARATOR ', '
    ),
    'General Member'
  ) AS board_role_2026_27
FROM active_members am
LEFT JOIN position_holding ph
  ON ph.uin = am.uin
  AND ph.academic_year = '2026-27'
LEFT JOIN board_position bp
  ON bp.position_id = ph.position_id
GROUP BY
  am.uin, am.member_name, am.total_check_ins, am.shpe_app_count, am.google_form_count
ORDER BY am.total_check_ins DESC, am.uin;


-- ============================================================================
-- Q13 (R7, R8, R12, R14, R16) — Transaction (START TRANSACTION ... COMMIT)
-- Atomically create a new planned event (event_id = 41) together with its
-- required position (R12) and pillar (R14) assignments, plus optional audience
-- (R8) and attendance metric target (R16) rows.
-- ============================================================================
START TRANSACTION;

INSERT INTO event (
  event_id, name, event_date, location, description,
  planned_budget, status, final_cost, summary, lessons_learned, main_organizer_uin
) VALUES (
  41,
  'Spring 2027 Kickoff Planning',
  '2027-01-14',
  'Student Center East 302',
  'Planning session for Spring 2027 chapter events and committee budgets.',
  125.00,
  'planned',
  NULL,
  NULL,
  NULL,
  '650000001'
);

INSERT INTO event_position (event_id, position_id) VALUES
  (41, 1),
  (41, 3);

INSERT INTO event_pillar (event_id, pillar_id) VALUES
  (41, 4),
  (41, 6);

INSERT INTO event_audience (event_id, audience) VALUES
  (41, 'board members'),
  (41, 'committee leads');

INSERT INTO event_metric (event_id, metric_id, target_value, actual_value) VALUES
  (41, 1, 35.00, NULL);

COMMIT;

SELECT
  v.event_id,
  v.event_name,
  v.event_date,
  v.status,
  v.main_organizer,
  v.responsible_positions,
  v.pillars
FROM v_event_summary v
WHERE v.event_id = 41;


-- ============================================================================
-- Q14 (R7, R8, R12, R14, R16) — DELETE through a foreign key (ON DELETE CASCADE)
-- Delete the demo event (event_id = 41), showing child row counts before and after
-- DELETE FROM event to prove ON DELETE CASCADE automatically removes dependent
-- rows across event_position, event_pillar, event_audience, and event_metric
-- (and leaves the base 40-event dataset intact).
-- ============================================================================
SELECT
  'before_delete' AS stage,
  (SELECT COUNT(*) FROM event          WHERE event_id = 41) AS event_rows,
  (SELECT COUNT(*) FROM event_position WHERE event_id = 41) AS position_rows,
  (SELECT COUNT(*) FROM event_pillar   WHERE event_id = 41) AS pillar_rows,
  (SELECT COUNT(*) FROM event_audience WHERE event_id = 41) AS audience_rows,
  (SELECT COUNT(*) FROM event_metric   WHERE event_id = 41) AS metric_rows;

DELETE FROM event WHERE event_id = 41;

SELECT
  'after_delete' AS stage,
  (SELECT COUNT(*) FROM event          WHERE event_id = 41) AS event_rows,
  (SELECT COUNT(*) FROM event_position WHERE event_id = 41) AS position_rows,
  (SELECT COUNT(*) FROM event_pillar   WHERE event_id = 41) AS pillar_rows,
  (SELECT COUNT(*) FROM event_audience WHERE event_id = 41) AS audience_rows,
  (SELECT COUNT(*) FROM event_metric   WHERE event_id = 41) AS metric_rows;

-- Separate ON DELETE RESTRICT check (commented out so mysql < queries.sql exits 0;
-- run inside START TRANSACTION ... ROLLBACK to verify ERROR 1451 on fk_event_main_organizer_uin):
--   START TRANSACTION;
--   DELETE FROM member WHERE uin = '650000001';
--   ROLLBACK;
