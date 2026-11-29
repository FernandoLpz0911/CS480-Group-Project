-- Invariant checks. Each statement returns a 'FAIL: ...' row only when its rule is violated.
SET NAMES utf8mb4;

-- Structure
SELECT 'FAIL: expected 19 tables' WHERE (SELECT COUNT(*) FROM information_schema.tables WHERE table_schema='shpe_cmt') <> 19;
SELECT CONCAT('FAIL: no primary key on ', t.table_name) FROM information_schema.tables t
 WHERE t.table_schema='shpe_cmt' AND NOT EXISTS (SELECT 1 FROM information_schema.table_constraints c
  WHERE c.table_schema='shpe_cmt' AND c.table_name=t.table_name AND c.constraint_type='PRIMARY KEY');
SELECT 'FAIL: expected 21 foreign keys' WHERE (SELECT COUNT(*) FROM information_schema.referential_constraints WHERE constraint_schema='shpe_cmt') <> 21;
SELECT 'FAIL: expected both R11 triggers on position_holding' WHERE (SELECT COUNT(*) FROM information_schema.triggers
 WHERE trigger_schema='shpe_cmt' AND event_object_table='position_holding'
   AND trigger_name IN ('trg_position_holding_one_chair_insert','trg_position_holding_one_chair_update')) <> 2;
SELECT 'FAIL: event.main_organizer_uin must RESTRICT' WHERE NOT EXISTS (SELECT 1 FROM information_schema.referential_constraints
 WHERE constraint_schema='shpe_cmt' AND constraint_name='fk_event_main_organizer_uin' AND delete_rule='RESTRICT');

-- Sample data: every non-lookup table has 20+ rows (pillar, smart_objective, metric, national_event keep their real size)
SELECT CONCAT('FAIL: fewer than 20 rows in ', t, ' (', n, ')') FROM (
            SELECT 'member' AS t, COUNT(*) AS n FROM member
  UNION ALL SELECT 'member_email', COUNT(*) FROM member_email
  UNION ALL SELECT 'board_position', COUNT(*) FROM board_position
  UNION ALL SELECT 'position_holding', COUNT(*) FROM position_holding
  UNION ALL SELECT 'organization', COUNT(*) FROM organization
  UNION ALL SELECT 'event', COUNT(*) FROM event
  UNION ALL SELECT 'event_audience', COUNT(*) FROM event_audience
  UNION ALL SELECT 'event_position', COUNT(*) FROM event_position
  UNION ALL SELECT 'event_lead', COUNT(*) FROM event_lead
  UNION ALL SELECT 'check_in', COUNT(*) FROM check_in
  UNION ALL SELECT 'event_pillar', COUNT(*) FROM event_pillar
  UNION ALL SELECT 'event_objective', COUNT(*) FROM event_objective
  UNION ALL SELECT 'event_metric', COUNT(*) FROM event_metric
  UNION ALL SELECT 'cohost', COUNT(*) FROM cohost
  UNION ALL SELECT 'national_registration', COUNT(*) FROM national_registration
) c WHERE n < 20;

-- Participation rules keys can't enforce (R14, R12, R2)
SELECT 'FAIL: event without pillar' FROM event e WHERE NOT EXISTS (SELECT 1 FROM event_pillar p WHERE p.event_id=e.event_id) LIMIT 1;
SELECT 'FAIL: event without position' FROM event e WHERE NOT EXISTS (SELECT 1 FROM event_position p WHERE p.event_id=e.event_id) LIMIT 1;
SELECT 'FAIL: member without email' FROM member m WHERE NOT EXISTS (SELECT 1 FROM member_email x WHERE x.uin=m.uin) LIMIT 1;

-- Shapes M4's queries need. Fall 2026 = 2026-08-24 .. 2026-12-12.
SELECT 'FAIL: fewer than 3 past events left completed (R20)'
 WHERE (SELECT COUNT(*) FROM event WHERE event_date < '2026-11-20' AND status='completed') < 3;
SELECT 'FAIL: no pillar with 0 events in Fall 2026 (R21)' WHERE NOT EXISTS (SELECT 1 FROM pillar p WHERE NOT EXISTS (
  SELECT 1 FROM event_pillar ep JOIN event e ON e.event_id=ep.event_id
   WHERE ep.pillar_id=p.pillar_id AND e.event_date BETWEEN '2026-08-24' AND '2026-12-12'));
SELECT 'FAIL: no pillar with exactly 1 event in Fall 2026 (R21)' WHERE NOT EXISTS (
  SELECT 1 FROM event_pillar ep JOIN event e ON e.event_id=ep.event_id
   WHERE e.event_date BETWEEN '2026-08-24' AND '2026-12-12' GROUP BY ep.pillar_id HAVING COUNT(*)=1);
SELECT 'FAIL: fewer than 5 missed metric targets on closed-out events (R22)'
 WHERE (SELECT COUNT(*) FROM event_metric m JOIN event e ON e.event_id=m.event_id
         WHERE e.status='closed out' AND m.actual_value < m.target_value) < 5;
SELECT 'FAIL: fewer than 5 members with no check-ins (R23)'
 WHERE (SELECT COUNT(*) FROM member m WHERE NOT EXISTS (SELECT 1 FROM check_in c WHERE c.uin=m.uin)) < 5;
SELECT 'FAIL: no position over budget (R24)' WHERE NOT EXISTS (
  SELECT 1 FROM event_position ep JOIN event e ON e.event_id=ep.event_id
   GROUP BY ep.position_id HAVING SUM(COALESCE(e.final_cost,0)) > SUM(e.planned_budget));
SELECT 'FAIL: fewer than 5 registered-but-absent (R25)'
 WHERE (SELECT COUNT(*) FROM national_registration WHERE attended = FALSE) < 5;

-- Escaping and utf8mb4 round trip. utf8mb4_bin, because the default collation is accent-insensitive ('Pena' = 'Peña').
SELECT 'FAIL: accent mangled' WHERE NOT EXISTS (SELECT 1 FROM member WHERE last_name='Peña' COLLATE utf8mb4_bin);
SELECT 'FAIL: apostrophe mangled' WHERE NOT EXISTS (SELECT 1 FROM member WHERE last_name='O''Brien' COLLATE utf8mb4_bin);
SELECT 'FAIL: event Día de Ciencias missing or mangled' WHERE NOT EXISTS (SELECT 1 FROM event WHERE name='Día de Ciencias' COLLATE utf8mb4_bin);
