# CS480-Group-Project

## Load the database

Needs MySQL 8.0.16 or later (CHECK constraints are enforced from 8.0.16). Tested with
`mysql  Ver 8.0.46 for Linux on x86_64 (MySQL Community Server - GPL)`.

```sh
mysql -u root -p < schema.sql
mysql -u root -p < data.sql
```

`schema.sql` drops and recreates the `shpe_cmt` database, so loading again resets it. `data.sql` is generated:
edit `tools/gen_data.py`, then run `python3 tools/gen_data.py data.sql` (`python` on Windows). Pass the file name
rather than using `>`: Windows PowerShell's `>` saves UTF-16, which MySQL can't load.

### Tests

Both scripts run in bash (Git Bash on Windows) and take connection flags from `MYSQL_OPTS`:

```sh
export MYSQL_OPTS="-u root -p"
bash tests/run_checks.sh        # reloads both files, then the invariant checks -> ALL CHECKS PASSED
bash tests/constraint_tests.sh  # statements the schema must reject, all rolled back -> ALL CONSTRAINT TESTS PASSED
```

`-p` asks for the password on every `mysql` call. To skip the prompts, put `user` and `password` under `[client]`
in `~/.my.cnf` and leave `MYSQL_OPTS` empty.

## Rebuild docs/D3_schema.pdf

The PDF is generated: edit `docs/m3/D3_notes.md` (or `schema.sql`, `data.sql`), then run

```sh
python3 tools/build_d3.py   # writes docs/D3_schema.pdf and docs/m3/schema_diagram.png
```

It needs Chrome, Edge or Chromium installed (it prints the PDF headlessly) and no Python packages. The schema
diagram and Appendix A (all of `schema.sql`) and Appendix B (row counts and first rows of `data.sql`) come straight
from the SQL files. The build stops if the table list in `D3_notes.md` no longer matches `schema.sql`, and prints
the lines to paste.
