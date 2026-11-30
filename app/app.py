"""SHPE UIC Chapter Management Tool, D5 front end: four features over the shpe_cmt MySQL database."""
import pymysql
from flask import Flask, render_template, request

from db import query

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
