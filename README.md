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

## Rebuild the D4 document

`tools/build_d4.py` runs every query in `queries.sql` against MySQL and prints the SQL with its real result, the
way `docs/D4_queries.pdf` was made:

```sh
python3 tools/build_d4.py                                  # local mysql client, flags from MYSQL_OPTS
MYSQL_CONTAINER=shpe-cmt-mysql python3 tools/build_d4.py   # or a Docker MySQL container
```

It writes `build/D4_queries.html` and `build/D4_queries.pdf` and leaves the submitted `docs/D4_queries.pdf`
alone, so the two can be compared. It reloads `schema.sql` and `data.sql`, checks that Q14's main-organizer
delete is refused (error 1451), and runs `queries.sql` end to end once more. Needs Chrome, Edge or Chromium, like
the D3 build.

## Run the front end (D5)

A Flask web app with four pages: **Events** (list), **Search**, **Pillar report** and **New event**. It runs on your
machine against your local `shpe_cmt` database. Needs Python 3.9+ and MySQL 8.0.16+. Run steps 1–5 in Windows
PowerShell from the repo root (the folder with `schema.sql`); for macOS or Linux, see
[On macOS or Linux](#on-macos-or-linux).

### 1. Load the database

PowerShell has no `<` redirect, so open the MySQL client and `source` the three files. The MySQL installer usually
doesn't put `mysql` on PATH; change `8.0` to your version's folder if needed:

```powershell
& "C:\Program Files\MySQL\MySQL Server 8.0\bin\mysql.exe" -u root -p
```

Then at the `mysql>` prompt:

```sql
source schema.sql
source data.sql
source queries.sql
exit
```

`queries.sql` creates the view `v_event_summary` that the app reads. Its Q13 adds demo event 41 and Q14 deletes it,
so you end with the 40 sample events. Run the three again any time to reset the data.

### 2. Install

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

If `Activate.ps1` says running scripts is disabled, run
`Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` (this window only) and activate again.

### 3. Configure the connection

```powershell
Copy-Item .env.example .env
notepad .env
```

Set `DB_PASSWORD` to your MySQL root password (and `DB_USER` or `DB_PORT` if yours differ). Git ignores `.env`;
never commit it.

### 4. Run

```powershell
flask --app app/app.py run
```

Open http://127.0.0.1:5000. Stop with Ctrl+C. Next time you only need `.venv\Scripts\Activate.ps1` and the
`flask` command.

### Or: one script for demo day

After steps 2 and 3 have been done once, this starts MySQL, reloads the three `.sql` files (so events added in
the app are wiped), runs the smoke test, starts the app and opens the browser:

```powershell
powershell -ExecutionPolicy Bypass -File .\run_demo.ps1
```

### 5. Check it (optional)

```powershell
python tests/smoke_frontend.py
```

It prints `SMOKE TEST PASSED`. It opens all four pages and tries the form's failure cases (unknown organizer UIN →
MySQL error 1452, negative budget → 3819, no pillar → form message), checking that nothing was saved. Then it adds
one event and deletes it.

### On macOS or Linux

`run_demo.sh` does what `run_demo.ps1` does. It needs Python 3.9+ and either Docker (Docker Desktop or OrbStack)
running or a local MySQL 8.0.16+ (`brew install mysql`):

```sh
cp .env.example .env    # set DB_PASSWORD; with Docker it becomes the new container's root password
bash run_demo.sh
```

The first run creates `.venv` and, with Docker, a `shpe-cmt-mysql` container (MySQL 8.0 on `DB_PORT`). Each run
reloads the three `.sql` files, runs the smoke test and serves the app on http://127.0.0.1:5001. It uses 5001 because
macOS's AirPlay Receiver already listens on Flask's default 5000; set `PORT=5002` to pick another port. To start the
app without the reload: `.venv/bin/python -m flask --app app/app.py run --port 5001`.

### If a page shows a MySQL error

- **2003 Can't connect**: MySQL isn't running (Services → MySQL80 → Start), or `DB_PORT` is wrong.
- **1045 Access denied**: wrong `DB_USER` or `DB_PASSWORD` in `.env`.
- **1146 Table 'shpe_cmt.v_event_summary' doesn't exist**: run `source queries.sql` (step 1).
