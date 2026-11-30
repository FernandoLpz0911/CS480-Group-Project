"""SHPE UIC Chapter Management Tool, D5 front end: four features over the shpe_cmt MySQL database."""
import pymysql
from flask import Flask, flash, redirect, render_template, request, url_for

from db import get_connection, query

app = Flask(__name__)
app.secret_key = "cs480-d5-local-only"  # signs the flash-message cookie; the app only runs on localhost


@app.template_filter()
def day(d):
    return f"{d:%b} {d.day}, {d.year}"  # Nov 4, 2026 (strftime's %-d doesn't work on Windows)


@app.errorhandler(pymysql.MySQLError)
def database_error(e):
    """MySQL down, wrong .env or a failed query: show MySQL's own error instead of a crash page."""
    return render_template("base.html", page_error=e.args), 500


# Feature 1: list page, read live from the D4 view.
@app.route("/")
@app.route("/events")
def events():
    rows = query(
        """SELECT v.event_id, v.event_name, v.event_date, v.pillars, v.main_organizer, v.status,
                  (SELECT COUNT(*) FROM check_in c WHERE c.event_id = v.event_id) AS check_ins,
                  (v.event_date < CURDATE() AND v.status <> 'closed out') AS needs_close_out
           FROM v_event_summary v
           ORDER BY v.event_date DESC, v.event_id DESC"""
    )
    return render_template("events.html", rows=rows)


SEARCH_SQL = """SELECT event_id, event_name, event_date, pillars, main_organizer, status
FROM v_event_summary
WHERE event_name LIKE %s AND (%s = '' OR pillars LIKE %s)
ORDER BY event_date DESC, event_id DESC"""


# Feature 2: search by name and/or pillar. The LIKE wildcards go in the params, not the SQL text.
@app.route("/search")
def search():
    q = request.args.get("q", "").strip()
    pillar = request.args.get("pillar", "")
    params = ("%" + q + "%", pillar, "%" + pillar + "%")
    return render_template(
        "search.html",
        rows=query(SEARCH_SQL, params),
        pillars=query("SELECT pillar_id, name FROM pillar ORDER BY pillar_id"),
        q=q, pillar=pillar, sql=SEARCH_SQL, params=params,
    )


# D4 Q3 with the semester window as two params.
REPORT_SQL = """SELECT p.pillar_id, p.name AS pillar_name,
  COUNT(e.event_id) AS events_held,
  CASE WHEN COUNT(e.event_id) < 2 THEN 'Yes' ELSE 'No' END AS below_two
FROM pillar p
LEFT JOIN event_pillar ep ON ep.pillar_id = p.pillar_id
LEFT JOIN event e ON e.event_id = ep.event_id
  AND e.event_date BETWEEN %s AND %s
  AND e.status IN ('completed', 'closed out')
GROUP BY p.pillar_id, p.name
ORDER BY events_held ASC, p.pillar_id"""


# Feature 3: report. LEFT JOIN keeps pillars with 0 events; fewer than 2 is flagged.
@app.route("/report")
def report():
    start = request.args.get("start") or "2026-08-01"
    end = request.args.get("end") or "2026-12-31"
    rows = query(REPORT_SQL, (start, end))
    top = max([r["events_held"] for r in rows] + [1])  # widest bar; 1 avoids dividing by 0
    return render_template("report.html", rows=rows, start=start, end=end, top=top, sql=REPORT_SQL)


DB_ERROR_HINTS = {
    1452: "No member has that organizer UIN.",
    3819: "A number breaks a CHECK rule: the budget and metric targets must be 0 or more.",
}


def event_form(errors=(), db_error=None):
    """The create form, refilled with whatever the user sent (request.form is empty on GET)."""
    return render_template(
        "new_event.html", form=request.form, errors=errors, db_error=db_error,
        db_hint=DB_ERROR_HINTS.get(db_error[0], "MySQL rejected the event.") if db_error else None,
        pillars=query("SELECT pillar_id, name FROM pillar ORDER BY pillar_id"),
        positions=query("SELECT position_id, title FROM board_position ORDER BY position_id"),
        metrics=query("SELECT metric_id, name, unit FROM metric ORDER BY metric_id"),
    )


# Feature 4: insert form. D4 Q13's transaction: the event and all its links save together or not at all.
@app.route("/events/new", methods=["GET", "POST"])
def new_event():
    if request.method == "GET":
        return event_form()
    f = request.form
    pillar_ids = f.getlist("pillar")
    position_ids = f.getlist("position")
    errors = []
    if not pillar_ids:
        errors.append("Pick at least one pillar. Keys can't require one, so the form checks it before any SQL runs.")
    if not position_ids:
        errors.append("Pick at least one responsible position. Keys can't require one, so the form checks it too.")
    if errors:
        return event_form(errors=errors)
    targets = [(m, t.strip()) for m, t in zip(f.getlist("metric_id"), f.getlist("target")) if t.strip()]

    conn = get_connection()
    try:
        conn.begin()  # START TRANSACTION
        with conn.cursor() as cur:
            # IDs aren't AUTO_INCREMENT; FOR UPDATE holds the lock so two saves can't take the same id.
            cur.execute("SELECT COALESCE(MAX(event_id), 0) + 1 AS next_id FROM event FOR UPDATE")
            event_id = cur.fetchone()["next_id"]
            cur.execute(
                """INSERT INTO event (event_id, name, event_date, location, description,
                                      planned_budget, status, main_organizer_uin)
                   VALUES (%s, %s, %s, %s, %s, %s, 'planned', %s)""",
                (event_id, f.get("name"), f.get("event_date"), f.get("location"), f.get("description"),
                 f.get("planned_budget"), f.get("main_organizer_uin", "").strip()),
            )
            cur.executemany("INSERT INTO event_pillar (event_id, pillar_id) VALUES (%s, %s)",
                            [(event_id, p) for p in pillar_ids])
            cur.executemany("INSERT INTO event_position (event_id, position_id) VALUES (%s, %s)",
                            [(event_id, p) for p in position_ids])
            # actual_value stays NULL until close-out
            cur.executemany("INSERT INTO event_metric (event_id, metric_id, target_value) VALUES (%s, %s, %s)",
                            [(event_id, m, t) for m, t in targets])
        conn.commit()
    except pymysql.MySQLError as e:
        conn.rollback()
        return event_form(db_error=e.args)
    finally:
        conn.close()
    flash(f'Saved "{f.get("name")}" as event {event_id}: {len(pillar_ids)} pillar(s), '
          f'{len(position_ids)} position(s), {len(targets)} metric target(s).')
    return redirect(url_for("events"))
