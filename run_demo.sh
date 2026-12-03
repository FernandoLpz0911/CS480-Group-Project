#!/usr/bin/env bash
# macOS/Linux version of run_demo.ps1: starts MySQL, reloads the sample data, runs the smoke test, starts the app.
# Run from anywhere:   bash run_demo.sh
# It RELOADS schema.sql, data.sql and queries.sql, so events added in the app are wiped (back to the 40 samples).
# Port 5001, not Flask's 5000: on macOS 12+ the AirPlay Receiver already listens on 5000. Override with PORT=...
set -euo pipefail
cd "$(dirname "$0")"
stop() { echo "$1" >&2; exit 1; }

if [ ! -f .env ]; then
    cp .env.example .env
    stop 'Created .env from .env.example. Put a MySQL password in DB_PASSWORD, then run this again.'
fi
# Read .env line by line instead of sourcing it, so a password with $ or spaces is taken literally.
while IFS='=' read -r key value; do
    case "$key" in DB_*) value="${value%$'\r'}"; export "$key=$value" ;; esac
done < .env
DB_HOST="${DB_HOST:-127.0.0.1}" DB_PORT="${DB_PORT:-3306}" DB_USER="${DB_USER:-root}" DB_PASSWORD="${DB_PASSWORD:-}"
PORT="${PORT:-5001}"

if [ ! -d .venv ]; then
    echo 'Creating .venv and installing requirements...'
    python3 -m venv .venv
    .venv/bin/python -m pip install -q -r requirements.txt || stop 'pip install failed; see the error above.'
fi
if lsof -nP -iTCP:"$PORT" -sTCP:LISTEN >/dev/null 2>&1; then
    stop "Port $PORT is already in use. Is the app already running? Or pick another: PORT=5002 bash run_demo.sh"
fi

# 1. MySQL: the shpe-cmt-mysql Docker container (created on first run) if Docker is running, else a local server.
container=shpe-cmt-mysql
if command -v docker >/dev/null 2>&1 && docker info >/dev/null 2>&1; then
    [ "$DB_USER" = root ] || stop 'The Docker path logs in as root: set DB_USER=root in .env.'
    if [ -z "$(docker ps -aq --filter "name=^${container}$")" ]; then
        [ -n "$DB_PASSWORD" ] || stop 'Set DB_PASSWORD in .env first; it becomes the new container'\''s root password.'
        echo "Creating the $container container (MySQL 8.0 on port $DB_PORT)..."
        MYSQL_ROOT_PASSWORD="$DB_PASSWORD" docker run -d --name "$container" -e MYSQL_ROOT_PASSWORD \
            -p "$DB_PORT:3306" mysql:8.0 >/dev/null || stop "Could not create the container. Is port $DB_PORT taken?"
    fi
    docker start "$container" >/dev/null || stop 'Could not start the MySQL container.'
    # -h 127.0.0.1: the image's first-run setup server listens on the socket only, so wait for the real one.
    mysql_run() { MYSQL_PWD="$DB_PASSWORD" docker exec -i -e MYSQL_PWD "$container" mysql -h 127.0.0.1 -u "$DB_USER" "$@"; }
else
    command -v mysql >/dev/null 2>&1 || stop 'Need Docker (Docker Desktop or OrbStack) running, or a local MySQL 8.0.16+ (brew install mysql).'
    # An option file keeps the password off the command line; it is deleted when the script exits.
    opt=$(mktemp)
    trap 'rm -f "$opt"' EXIT
    chmod 600 "$opt"
    printf '[client]\nuser=%s\npassword="%s"\nhost=%s\nport=%s\n' "$DB_USER" "$DB_PASSWORD" "$DB_HOST" "$DB_PORT" > "$opt"
    mysql_run() { mysql --defaults-extra-file="$opt" "$@"; }
fi

echo 'Waiting for MySQL...'
for _ in $(seq 30); do
    mysql_run -e 'SELECT 1' >/dev/null 2>&1 && break
    sleep 2
done
mysql_run -e 'SELECT 1' >/dev/null 2>&1 || stop 'MySQL did not answer. Check DB_USER and DB_PASSWORD in .env (or: brew services start mysql).'

# 2. A fresh copy of the database: 40 sample events, the view the app reads. queries.sql prints tables; hide them.
for file in schema.sql data.sql queries.sql; do
    echo "Loading $file..."
    mysql_run < "$file" >/dev/null || stop "Loading $file failed; see the error above."
done

# 3. The smoke test: all four pages, the form's failure paths, one insert that it deletes again.
.venv/bin/python tests/smoke_frontend.py || stop 'Smoke test failed; see the error above.'

# 4. The app. The browser opens a few seconds later, once Flask is listening.
[ -n "${opt:-}" ] && rm -f "$opt"   # the app reads .env itself; the option file isn't needed any more
url="http://127.0.0.1:$PORT"
opener=$(command -v open || command -v xdg-open || true)
[ -n "$opener" ] && (sleep 3; "$opener" "$url" >/dev/null 2>&1) &
echo "Starting the app at $url  (Ctrl+C to stop)"
.venv/bin/python -m flask --app app/app.py run --port "$PORT"
