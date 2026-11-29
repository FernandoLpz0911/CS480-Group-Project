#!/usr/bin/env bash
# Statements the schema must reject, each with its expected MySQL error code, plus one delete that must cascade.
# Runs against an already loaded shpe_cmt (run tests/run_checks.sh first). Every case rolls back.
# Connection flags come from MYSQL_OPTS (e.g. export MYSQL_OPTS="-u root -p").
set -uo pipefail

# Seed rows use IDs that data.sql never uses, so a seed can't collide with sample data and fake a pass.
SEED="INSERT INTO member (uin, first_name, last_name, phone) VALUES
        ('999000001','Test','One','312-555-0198'), ('999000002','Test','Two','312-555-0199');
      INSERT INTO board_position VALUES (9001,'Test Position A','a@example.org'), (9002,'Test Position B','b@example.org');
      INSERT INTO pillar VALUES (9001,'Test Pillar');
      INSERT INTO event (event_id, name, event_date, location, description, main_organizer_uin)
        VALUES (9001,'Test Event','2099-01-01','Nowhere','Seed row','999000001');
      INSERT INTO check_in VALUES ('999000001', 9001, '2099-01-01 18:00:00', 'SHPE App');
      INSERT INTO event_pillar VALUES (9001, 9001)"
SEED=${SEED//$'\n'/ }

status=0

expect_error() {  # expect_error CODE "SQL"
  local out
  out=$(mysql ${MYSQL_OPTS:-} shpe_cmt -e "START TRANSACTION; $SEED; $2; ROLLBACK;" 2>&1)
  if ! grep -q "ERROR $1" <<<"$out"; then
    echo "FAIL: expected ERROR $1 from: $2"
    echo "      got: ${out:-no error}"
    status=1
  fi
}

EVENT="INSERT INTO event (event_id, name, event_date, location, description, main_organizer_uin"
HOLD="INSERT INTO position_holding (uin, position_id, academic_year, role) VALUES"

expect_error 1062 "INSERT INTO check_in VALUES ('999000001', 9001, '2099-01-01 19:00:00', 'Google Form')"
expect_error 1452 "INSERT INTO check_in VALUES ('999009999', 9001, '2099-01-01 18:00:00', 'SHPE App')"
expect_error 1451 "DELETE FROM member WHERE uin='999000001'"
expect_error 3819 "$EVENT, planned_budget) VALUES (9002,'Bad budget','2099-01-02','Nowhere','x','999000001',-5)"
expect_error 3819 "$EVENT, status, final_cost, lessons_learned) VALUES (9002,'No summary','2099-01-02','Nowhere','x','999000001','closed out',10,'Book the room earlier')"
expect_error 3819 "$EVENT, status, final_cost) VALUES (9002,'Cost before close-out','2099-01-02','Nowhere','x','999000001','completed',10)"
# A role that fits VARCHAR(8); 'president' (9 chars) is rejected as too long (1406) before the CHECK ever runs.
expect_error 3819 "$HOLD ('999000001', 9001, '2099-00', 'advisor')"
expect_error 1062 "$HOLD ('999000001', 9001, '2099-00', 'chair'), ('999000002', 9001, '2099-00', 'chair')"
# R11 triggers: a member can't chair two positions in one year, by INSERT or by UPDATE (SIGNAL = ERROR 1644).
expect_error 1644 "$HOLD ('999000001', 9001, '2099-00', 'chair'), ('999000001', 9002, '2099-00', 'chair')"
expect_error 1644 "$HOLD ('999000001', 9001, '2099-00', 'chair'), ('999000001', 9002, '2099-00', 'co-chair');
  UPDATE position_holding SET role='chair' WHERE uin='999000001' AND position_id=9002"
expect_error 1048 "$EVENT) VALUES (9002,'No organizer','2099-01-02','Nowhere','x',NULL)"

# Must succeed: deleting an event also deletes its check_in and event_pillar rows.
out=$(mysql ${MYSQL_OPTS:-} -N -B shpe_cmt -e "START TRANSACTION; $SEED; DELETE FROM event WHERE event_id=9001; SELECT (SELECT COUNT(*) FROM check_in WHERE event_id=9001) + (SELECT COUNT(*) FROM event_pillar WHERE event_id=9001); ROLLBACK;" 2>&1)
if [ "$out" != "0" ]; then
  echo "FAIL: deleting event 9001 left junction rows or errored: $out"
  status=1
fi

# Must succeed: the update trigger doesn't count the row being updated as a second chair.
out=$(mysql ${MYSQL_OPTS:-} shpe_cmt -e "START TRANSACTION; $SEED; $HOLD ('999000001', 9001, '2099-00', 'chair');
  UPDATE position_holding SET role='chair' WHERE uin='999000001'; ROLLBACK;" 2>&1)
if [ -n "$out" ]; then
  echo "FAIL: re-saving a chair row was rejected: $out"
  status=1
fi

[ "$status" -eq 0 ] && echo "ALL CONSTRAINT TESTS PASSED"
exit "$status"
