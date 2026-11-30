"""D5 smoke test: drives the four features through Flask's test client against the real database.

Needs the three .sql files loaded and .env filled in. From the repo root:
    python tests/smoke_frontend.py        ->  SMOKE TEST PASSED
It adds one event and deletes it again, so the data ends unchanged.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "app"))
from app import app  # noqa: E402
from db import get_connection, query  # noqa: E402

COUNTS = """SELECT (SELECT COUNT(*) FROM event) AS events, (SELECT COUNT(*) FROM event_pillar) AS pillars,
  (SELECT COUNT(*) FROM event_position) AS positions, (SELECT COUNT(*) FROM event_metric) AS metrics"""
NAME = "Smoke Test Event"

client = app.test_client()
before = query(COUNTS)[0]


def page(url):
    r = client.get(url)
    assert r.status_code == 200, (url, r.status_code)
    return r.get_data(as_text=True)


# Features 1-3
assert page("/").count("<tr>") == before["events"] + 1, "list: one row per event plus the header"
assert "No events match" in page("/search?q=zzzz-no-such-event")
assert "4 results" in page("/search?q=workshop")
assert page("/report").count("<tr>") == 7, "report: all 6 pillars, even with 0 events"
assert NAME not in page("/events/new")

# Feature 4: each failure shows the reason, keeps the input and saves nothing
good = {"name": NAME, "event_date": "2027-01-20", "location": "SCE 605", "description": "From smoke_frontend.py",
        "planned_budget": "50", "main_organizer_uin": "650000001", "pillar": ["1", "4"], "position": ["1"],
        "metric_id": ["1", "2", "3", "4", "5", "6"], "target": ["30", "", "", "", "", ""]}
for change, expected in [
    ({"main_organizer_uin": "650009999"}, "MySQL error 1452"),
    ({"planned_budget": "-5"}, "MySQL error 3819"),
    ({"target": ["-1", "", "", "", "", ""]}, "MySQL error 3819"),
    ({"pillar": []}, "at least one pillar"),
    ({"position": []}, "at least one responsible position"),
]:
    body = client.post("/events/new", data={**good, **change}).get_data(as_text=True)
    assert expected in body, (change, expected)
    assert NAME in body, ("input not kept", change)
    assert query(COUNTS)[0] == before, ("partial save after", change)

# Feature 4: success saves the event and its links, then redirects to the list with a message
try:
    body = client.post("/events/new", data=good, follow_redirects=True).get_data(as_text=True)
    assert "Saved &#34;" + NAME in body or 'Saved "' + NAME in body, "flash message missing"
    after = query(COUNTS)[0]
    assert after == {"events": before["events"] + 1, "pillars": before["pillars"] + 2,
                     "positions": before["positions"] + 1, "metrics": before["metrics"] + 1}, after
finally:
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM event WHERE name = %s", (NAME,))  # child rows go by ON DELETE CASCADE
        conn.commit()
    finally:
        conn.close()

assert query(COUNTS)[0] == before, "cleanup left rows behind"
print("SMOKE TEST PASSED")
