#!/usr/bin/env bash
# Fresh load of schema.sql + data.sql, then the invariant checks in tests/checks.sql.
# Connection flags come from MYSQL_OPTS (e.g. export MYSQL_OPTS="-u root -p"). Exit 1 on any FAIL row.
set -euo pipefail
cd "$(dirname "$0")/.."

mysql ${MYSQL_OPTS:-} < schema.sql
mysql ${MYSQL_OPTS:-} < data.sql
out=$(mysql ${MYSQL_OPTS:-} -N -B shpe_cmt < tests/checks.sql)

if grep -q FAIL <<<"$out"; then
  grep FAIL <<<"$out"
  exit 1
fi
echo "ALL CHECKS PASSED"
