-- Invariant checks. Each statement returns a 'FAIL: ...' row only when its rule is violated.

-- Structure
SELECT 'FAIL: expected 19 tables' WHERE (SELECT COUNT(*) FROM information_schema.tables WHERE table_schema='shpe_cmt') <> 19;
SELECT CONCAT('FAIL: no primary key on ', t.table_name) FROM information_schema.tables t
 WHERE t.table_schema='shpe_cmt' AND NOT EXISTS (SELECT 1 FROM information_schema.table_constraints c
  WHERE c.table_schema='shpe_cmt' AND c.table_name=t.table_name AND c.constraint_type='PRIMARY KEY');
SELECT 'FAIL: expected 21 foreign keys' WHERE (SELECT COUNT(*) FROM information_schema.referential_constraints WHERE constraint_schema='shpe_cmt') <> 21;
SELECT 'FAIL: event.main_organizer_uin must RESTRICT' WHERE NOT EXISTS (SELECT 1 FROM information_schema.referential_constraints
 WHERE constraint_schema='shpe_cmt' AND constraint_name='fk_event_main_organizer_uin' AND delete_rule='RESTRICT');
