#!/usr/bin/env python3
"""Rebuild the D4 document by running queries.sql live against MySQL 8 and printing every result.

    python3 tools/build_d4.py                                  # local mysql client, flags from MYSQL_OPTS
    MYSQL_CONTAINER=shpe-cmt-mysql python3 tools/build_d4.py   # or a Docker MySQL container

Writes build/D4_queries.html and build/D4_queries.pdf; the submitted docs/D4_queries.pdf is never touched.
It RELOADS shpe_cmt from schema.sql and data.sql (twice), so run it on a development database only.
Needs Chrome, Edge or Chromium for the PDF, like tools/build_d3.py.
"""
from __future__ import annotations

import html
import os
import re
import shlex
import shutil
import subprocess
import tempfile

from build_d3 import ROOT, chrome

QUERIES_SQL = ROOT / "queries.sql"
OUT_DIR = ROOT / "build"
OUT_HTML = OUT_DIR / "D4_queries.html"
OUT_PDF = OUT_DIR / "D4_queries.pdf"
MYSQL_CONTAINER = os.environ.get("MYSQL_CONTAINER", "")
REF_DATE = "2026-11-29"

QUERY_META = [
    {
        "id": "Q1",
        "req": "R7, R12, R13, R14",
        "title": "Reusable event summary view and upcoming planned events (D5 front end)",
        "tags": ["CREATE VIEW", "3+ table JOIN"],
        "max_rows": 10,
        "note": "Creates <code>v_event_summary</code> with a six-table join (defensive left joins on child tables). Q2 and Q13 reuse it; uses <code>2026-11-29</code> as the Fall 2026 reference date (substitute <code>CURDATE()</code> in D5).",
    },
    {
        "id": "Q2",
        "req": "R20, R2",
        "title": "Events past their date that are not yet closed out, with main organizer contact info",
        "tags": ["Uses VIEW (Q1)"],
        "max_rows": 10,
        "note": "Reads from <code>v_event_summary</code> created in Q1 and left-joins <code>member_email</code> so officers can follow up on overdue close-outs as of <code>2026-11-29</code>.",
    },
    {
        "id": "Q3",
        "req": "R4, R14, R21",
        "title": "Fall 2026 events held per pillar, with pillars below two events flagged",
        "tags": ["Outer JOIN (unmatched rows)", "3-table JOIN"],
        "max_rows": 10,
        "note": "Counts completed and closed-out events in the Fall 2026 chapter reporting window (August 1 through December 31). The outer joins keep all six pillars.",
    },
    {
        "id": "Q4",
        "req": "R6, R16, R22",
        "title": "Missed metric targets on closed-out events, ranked by lowest % achieved",
        "tags": ["CTE", "3-table JOIN"],
        "max_rows": 10,
        "note": "Compares recorded results with targets (including metric units) for closed-out events and lists shortfalls by lowest percentage achieved.",
    },
    {
        "id": "Q5",
        "req": "R1, R7, R17, R23",
        "title": "All members ranked by Fall 2026 check-ins, with their latest attended event",
        "tags": ["Outer JOIN", "CTE", "3-table JOIN", "Window Function (PARTITION BY)"],
        "max_rows": 7,
        "tail_rows": 2,
        "note": "Counts check-ins during the Fall 2026 chapter reporting window (August 1 through December 31). Equal counts share a rank. The latest attended event is drawn from all recorded semesters.",
    },
    {
        "id": "Q6",
        "req": "R3, R7, R12, R24",
        "title": "Budget and cost totals for every board position, with overruns flagged",
        "tags": ["GROUP BY", "Outer JOIN", "3-table JOIN", "CTE"],
        "max_rows": 9,
        "tail_rows": 3,
        "note": "<code>planned_all</code> includes open events. Variance compares actual cost with the budget for the same closed-out events. Each responsible position receives the full amounts for its events.",
    },
    {
        "id": "Q7",
        "req": "R1, R10, R19, R25",
        "title": "Registrants, attendance, and sponsorship for a selected National event",
        "tags": ["3-table JOIN", "Window Function (PARTITION BY)"],
        "max_rows": 10,
        "note": "The sample selects NILA 2026 (event ID 4). Every registrant is listed, with no-shows first. Total sponsorship is partitioned by National event and covers every registrant.",
    },
    {
        "id": "Q8",
        "req": "R9, R18",
        "title": "Partner organizations that co-hosted at least 2 chapter events",
        "tags": ["GROUP BY + HAVING", "3-table JOIN"],
        "max_rows": 10,
        "note": "Identifies recurring company, student org, and SHPE chapter partners using <code>HAVING COUNT(c.event_id) &gt;= 2</code>.",
    },
    {
        "id": "Q9",
        "req": "R5, R7, R15, R17",
        "title": "Events with above-average attendance and the SMART objectives they supported",
        "tags": ["CTE", "Scalar Subquery", "Outer JOIN", "3+ table JOIN"],
        "max_rows": 10,
        "note": "The average uses chapter events with at least one check-in.",
    },
    {
        "id": "Q10",
        "req": "R4, R7, R14",
        "title": "Two events with the latest dates per pillar, including planned events",
        "tags": ["Window Function (PARTITION BY)", "CTE", "3-table JOIN"],
        "max_rows": 12,
        "note": "Uses <code>ROW_NUMBER() OVER (PARTITION BY p.pillar_id ORDER BY e.event_date DESC, e.event_id DESC)</code>.",
    },
    {
        "id": "Q11",
        "req": "R3, R7, R12",
        "title": "Top two cost ranks per board position and cumulative spend as of each event",
        "tags": ["Window Function (PARTITION BY)", "CTE", "3-table JOIN"],
        "max_rows": 12,
        "note": "Includes ties at either cost rank. The running total uses all positive-cost closed-out events assigned to the position.",
    },
    {
        "id": "Q12",
        "req": "R1, R11, R17",
        "title": "Most engaged members (13+ check-ins), check-in method split, and 2026\u201127 board role",
        "tags": ["GROUP BY + HAVING", "CTE", "Outer JOIN", "3+ table JOIN"],
        "max_rows": 14,
        "note": "Computes check-ins in a CTE first so members holding two board roles (e.g., Sofia Medina: chair + co-chair) never double-count attendance.",
    },
    {
        "id": "Q13",
        "req": "R7, R8, R12, R14, R16",
        "title": "Create a planned event with required positions and pillars in one transaction",
        "tags": ["Transaction (START TRANSACTION ... COMMIT)", "INSERT through FK", "Uses VIEW (Q1)"],
        "max_rows": 10,
        "note": "Inserts required position and pillar assignments (R12, R14) plus optional audiences and a metric target. The view displays the committed event.",
    },
    {
        "id": "Q14",
        "req": "R7, R8, R12, R14, R16",
        "title": "Delete the demo event and verify its dependent rows cascade",
        "tags": ["DELETE through FK (ON DELETE)", "Scalar Subquery"],
        "max_rows": 10,
        "note": "<code>ON DELETE CASCADE</code> removes the demo event's rows from four child tables. A separate check (documented at the end of Q14) verifies the main-organizer restriction.",
    },
]

COVERAGE_ROWS = [
    ("join of 3 or more tables", "2", "11", "Q1 and Q3–Q12, including joins within CTEs"),
    ("GROUP BY with HAVING", "2", "2", "Q8 (R18), Q12 (R17)"),
    ("subquery or CTE", "2", "8", "Q4, Q5, Q6, Q9–Q12, Q14"),
    ("window function with PARTITION BY", "2", "4", "Q5 (SUM, ROW_NUMBER), Q7 (SUM), Q10 (ROW_NUMBER), Q11 (DENSE_RANK, SUM)"),
    ("outer join / set op keeping unmatched rows", "1", "5", "Q3 (0-event pillar), Q5 (0-check-in members), Q6 (0-event positions), Q9, Q12"),
    ("INSERT/UPDATE/DELETE through a foreign key", "1", "2", "Q13 (INSERT across 5 tables, 8 FKs), Q14 (ON DELETE CASCADE + separate RESTRICT check)"),
    ("CREATE VIEW used by a later query", "1", "1", "Q1 creates v_event_summary → used by Q2 (R20) & Q13"),
    ("transaction (START TRANSACTION ... COMMIT)", "1", "1", "Q13 (atomic event + position + pillar + audience + metric)"),
]


def parse_query_blocks(sql_text: str) -> dict[str, str]:
    pattern = re.compile(
        r"^-- =+\n-- (Q\d+)\b.*?\n-- =+\n(.*?)(?=\n-- =+\n-- Q\d+\b|\Z)",
        re.M | re.S,
    )
    blocks = {}
    for m in pattern.finditer(sql_text):
        blocks[m.group(1)] = m.group(2).strip()
    return blocks


def _has_sql(stmt: str) -> bool:
    return any(
        line.strip() and not line.strip().startswith("--")
        for line in stmt.splitlines()
    )


def run_mysql_block(sql: str) -> list[tuple[list[str], list[list[str]]]]:
    """Run a SQL block in the build container and parse tab-separated results."""
    # mysql -B outputs header + rows separated by tabs; multiple SELECTs concatenate headers.
    # Split statements safely by semicolon at line end, skipping comment-only fragments.
    stmts = [s.strip() for s in re.split(r";\s*(?:\n|$)", sql) if _has_sql(s)]
    results: list[tuple[list[str], list[list[str]]]] = []
    # Run transaction blocks together if START TRANSACTION is present.
    if any(re.match(r"(?i)^START\s+TRANSACTION\b", s) for s in stmts):
        # Find where COMMIT ends, execute transaction as one invocation, then remaining SELECTs
        idx_commit = next(i for i, s in enumerate(stmts) if re.match(r"(?i)^COMMIT\b", s))
        tx_sql = "USE shpe_cmt;\n" + ";\n".join(stmts[: idx_commit + 1]) + ";\n"
        _exec_raw(tx_sql)
        rest = stmts[idx_commit + 1 :]
    else:
        rest = stmts

    for st in rest:
        out = _exec_raw("USE shpe_cmt;\n" + st + ";\n")
        if out.strip():
            lines = [line.split("\t") for line in out.splitlines() if line.strip()]
            results.append((lines[0], lines[1:]))
    return results


def _run_mysql(sql: str) -> subprocess.CompletedProcess[str]:
    client = ["--default-character-set=utf8mb4", "--batch", "--raw"]
    if MYSQL_CONTAINER:  # root inside the container, with the password the container was created with
        cmd = ["docker", "exec", "-i", MYSQL_CONTAINER, "sh", "-c",
               'if [ -n "${MYSQL_ROOT_PASSWORD:-}" ]; then export MYSQL_PWD="$MYSQL_ROOT_PASSWORD"; fi\n'
               "exec mysql -uroot " + " ".join(client)]
    else:  # same connection flags as tests/run_checks.sh
        cmd = ["mysql", *shlex.split(os.environ.get("MYSQL_OPTS", "")), *client]
    return subprocess.run(
        cmd,
        input=sql,
        text=True,
        encoding="utf-8",
        capture_output=True,
    )


def _exec_raw(sql: str) -> str:
    proc = _run_mysql(sql)
    if proc.returncode != 0:
        raise RuntimeError(f"MySQL error:\n{proc.stderr}\nSQL:\n{sql}")
    return proc.stdout


def test_restrict_error() -> str:
    proc = _run_mysql(
        "USE shpe_cmt; START TRANSACTION; "
        "DELETE FROM member WHERE uin = '650000001'; ROLLBACK;"
    )
    if (proc.returncode == 0 or "ERROR 1451" not in proc.stderr
            or "fk_event_main_organizer_uin" not in proc.stderr):
        raise RuntimeError(f"Expected the main organizer FK to reject deletion. {proc.stderr}")
    return " ".join(proc.stderr.splitlines()).strip()


def reset_db() -> None:
    for fname in ("schema.sql", "data.sql"):
        sql = (ROOT / fname).read_text(encoding="utf-8")
        _exec_raw(sql)


NOWRAP_COLS = {
    "event_id", "event_date", "status", "days_past_event", "organizer_phone",
    "phone", "uin", "pillar_id", "position_id", "org_id", "national_event_id", "event_year",
    "planned_budget", "final_cost", "planned_all", "planned_closed",
    "budget_variance", "sponsorship_amount", "total_sponsorship", "target_value", "actual_value",
    "unit", "shortfall", "pct_achieved", "recency_rank", "cost_rank", "cumulative_spend",
    "total_check_ins", "shpe_app_count", "google_form_count", "check_ins",
    "avg_check_ins", "closed_events", "cohosted_events", "combined_budget",
    "events_held", "below_two", "attendance_rank", "fall_check_ins", "latest_event_date",
    "stage", "event_rows", "position_rows", "pillar_rows",
    "audience_rows", "metric_rows", "org_type",
}


def render_table(
    headers: list[str],
    rows: list[list[str]],
    max_rows: int,
    tail_rows: int = 0,
    row_note: str | None = None,
) -> str:
    shown = rows[:max_rows]
    tail_rows = min(tail_rows, len(rows) - len(shown))
    cls = "res wide" if len(headers) >= 8 else "res"
    nw = ' class="nw"'  # outside the f-strings: a backslash inside {} is a SyntaxError before Python 3.12
    th = "".join(
        f"<th{nw if h in NOWRAP_COLS else ''}>{html.escape(h)}</th>"
        for h in headers
    )
    trs = []
    for i, r in enumerate(shown + (rows[-tail_rows:] if tail_rows else [])):
        if tail_rows and i == len(shown):
            trs.append(f'<tr><td colspan="{len(headers)}">…</td></tr>')
        tds = "".join(
            f"<td{nw if headers[j] in NOWRAP_COLS else ''}>{html.escape(c)}</td>"
            for j, c in enumerate(r)
        )
        trs.append(f"<tr>{tds}</tr>")
    if row_note is not None:
        more = f'<div class="row-note">{html.escape(row_note)}</div>'
    elif tail_rows:
        more = f'<div class="row-note">Showing first {max_rows} and last {tail_rows} of {len(rows)} rows returned by MySQL 8.0.</div>'
    elif len(rows) > max_rows:
        more = f'<div class="row-note">Showing first {max_rows} of {len(rows)} rows returned by MySQL 8.0.</div>'
    else:
        more = f'<div class="row-note">{len(rows)} row{"s" if len(rows) != 1 else ""} returned by MySQL 8.0.</div>'
    return f'<table class="{cls}"><thead><tr>{th}</tr></thead><tbody>{"".join(trs)}</tbody></table>{more}'


def build_html(blocks: dict[str, str], outputs: dict[str, list[tuple[list[str], list[list[str]]]]], restrict_err: str, mysql_ver: str, ref_date: str) -> str:
    cov_trs = "".join(
        f"<tr><td>{html.escape(t)}</td><td class='c'>{mn}</td><td class='c'><strong>{cnt}</strong></td><td>{html.escape(qs)}</td></tr>"
        for t, mn, cnt, qs in COVERAGE_ROWS
    )
    idx_trs = "".join(
        f"<tr><td class='nw'><strong>{m['id']}</strong></td><td class='nw'>{html.escape(m['req'])}</td>"
        f"<td>{html.escape(m['title'])}</td><td>{html.escape(', '.join(m['tags']))}</td></tr>"
        for m in QUERY_META
    )

    q_sections = []
    for meta in QUERY_META:
        qid = meta["id"]
        sql = blocks[qid]
        res_sets = outputs[qid]
        tags_html = "".join(f'<span class="tag">{html.escape(t)}</span>' for t in meta["tags"])

        if qid == "Q14" and len(res_sets) == 2:
            headers = res_sets[0][0]
            combined = res_sets[0][1] + res_sets[1][1]
            res_html = render_table(
                headers,
                combined,
                10,
                row_note="2 rows (before and after DELETE) returned by MySQL 8.0.",
            )
            res_html += (
                f'<div class="restrict-box"><strong>Separate ON DELETE RESTRICT check</strong> '
                f'(<code>DELETE FROM member WHERE uin = \'650000001\';</code>): '
                f'<code>{html.escape(restrict_err)}</code></div>'
            )
        else:
            res_html = "".join(
                render_table(h, r, meta["max_rows"], meta.get("tail_rows", 0))
                for h, r in res_sets
            )

        q_sections.append(f"""
        <article class="qcard">
          <div class="qhead">
            <div class="qtitle"><strong>{qid} ({html.escape(meta['req'])})</strong>: {html.escape(meta['title'])}</div>
            <div class="qtags">{tags_html}</div>
          </div>
          <p class="qnote">{meta['note']}</p>
          <div class="qlabel">SQL</div>
          <pre class="sql"><code>{html.escape(sql)}</code></pre>
          <div class="qlabel">Result</div>
          {res_html}
        </article>
        """)

    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>CS 480 D4 Queries: SHPE UIC Chapter Management Tool</title>
<style>
  @page {{
    size: letter portrait;
    margin: 0.48in 0.5in 0.52in 0.5in;
    @bottom-center {{
      content: counter(page) " / " counter(pages);
      font-family: Georgia, "Times New Roman", serif;
      font-size: 8.8pt;
      color: #555;
    }}
  }}
  * {{ box-sizing: border-box; }}
  body {{
    font-family: Georgia, "Times New Roman", serif;
    color: #1a1a1a;
    font-size: 9.2pt;
    line-height: 1.38;
    margin: 0;
  }}
  h1 {{
    font-size: 16.5pt;
    margin: 0 0 4px 0;
    color: #111;
  }}
  h2 {{
    font-size: 11.5pt;
    margin: 13px 0 6px 0;
    padding-bottom: 3px;
    border-bottom: 1.2px solid #1b365d;
    color: #1b365d;
    break-after: avoid;
    page-break-after: avoid;
  }}
  .section-break {{
    break-before: page;
    page-break-before: always;
    margin-top: 0;
  }}
  .meta {{
    font-size: 9pt;
    color: #333;
    margin: 0 0 8px 0;
  }}
  .intro {{
    margin: 0 0 10px 0;
  }}
  code {{
    font-family: "SFMono-Regular", Menlo, Consolas, monospace;
    font-size: 8pt;
    background: #f3f5f8;
    padding: 1px 3px;
    border-radius: 2px;
  }}
  table {{
    width: 100%;
    border-collapse: collapse;
    margin: 5px 0 3px 0;
    font-size: 8pt;
    font-family: -apple-system, BlinkMacSystemFont, "Helvetica Neue", Arial, sans-serif;
  }}
  table.wide {{
    font-size: 7.3pt;
  }}
  table.wide th, table.wide td {{
    padding: 3px 4px;
  }}
  th {{
    background: #1b365d;
    color: #fff;
    text-align: left;
    padding: 3.5px 5px;
    border: 1px solid #1b365d;
    font-weight: 600;
  }}
  td {{
    padding: 3px 5px;
    border: 1px solid #cfd6df;
    vertical-align: top;
    word-break: normal;
    overflow-wrap: normal;
  }}
  th.nw, td.nw {{
    white-space: nowrap;
  }}
  tr:nth-child(even) td {{
    background: #f8fafc;
  }}
  td.c, th.c {{ text-align: center; }}
  .qcard {{
    border: 1px solid #d4dbe4;
    border-top: 2.5px solid #1b365d;
    border-radius: 3px;
    padding: 7px 10px 8px 10px;
    margin: 9px 0;
    break-inside: avoid;
    page-break-inside: avoid;
  }}
  .qhead {{
    display: flex;
    justify-content: space-between;
    align-items: flex-start;
    gap: 8px;
    margin-bottom: 2px;
  }}
  .qtitle {{
    font-size: 9.8pt;
    color: #111;
  }}
  .qtags {{
    display: flex;
    flex-wrap: wrap;
    gap: 4px;
    justify-content: flex-end;
    flex-shrink: 0;
  }}
  .tag {{
    font-family: -apple-system, BlinkMacSystemFont, "Helvetica Neue", Arial, sans-serif;
    font-size: 7pt;
    font-weight: 600;
    color: #1b365d;
    background: #e8eef6;
    border: 1px solid #c3d2e6;
    padding: 1px 5px;
    border-radius: 9px;
    white-space: nowrap;
  }}
  .qnote {{
    margin: 2px 0 5px 0;
    font-size: 8.3pt;
    color: #444;
  }}
  .qlabel {{
    font-family: -apple-system, BlinkMacSystemFont, "Helvetica Neue", Arial, sans-serif;
    font-size: 7.4pt;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.04em;
    color: #1b365d;
    margin: 4px 0 2px 0;
  }}
  pre.sql {{
    margin: 0 0 5px 0;
    padding: 6px 8px;
    background: #f6f8fa;
    border: 1px solid #dfe5ec;
    border-radius: 2px;
    overflow-x: auto;
    line-height: 1.28;
  }}
  pre.sql code {{
    background: none;
    padding: 0;
    font-size: 7.5pt;
    white-space: pre-wrap;
  }}
  .row-note {{
    font-family: -apple-system, BlinkMacSystemFont, "Helvetica Neue", Arial, sans-serif;
    font-size: 7.4pt;
    color: #555;
    margin-top: 2px;
    text-align: right;
  }}
  .restrict-box {{
    margin-top: 5px;
    padding: 5px 8px;
    background: #fff6f5;
    border-left: 3px solid #b42318;
    font-size: 7.7pt;
    color: #3a1a1a;
  }}
</style>
</head>
<body>
  <h1>CS 480 D4 Queries: SHPE UIC Chapter Management Tool</h1>
  <p class="meta"><strong>Team:</strong> Fernando Lopez, Andres Popoca, Esteban Garcia Taquez, Haitian Zhu &nbsp;&middot;&nbsp; <strong>Reference date:</strong> {html.escape(ref_date)} &nbsp;&middot;&nbsp; <strong>Engine:</strong> MySQL {html.escape(mysql_ver)}</p>
  <p class="intro">
    This deliverable contains <strong>14 MySQL queries</strong> for the D1 requirements, including the six reporting tasks R20&ndash;R25. The results use the D3 sample data. To reproduce them, load <code>schema.sql</code>, <code>data.sql</code>, and <code>queries.sql</code> in that order on a clean MySQL 8.0.16+ instance. Q1 and Q2 use <code>{html.escape(ref_date)}</code> as the Fall 2026 reference date so results remain reproducible after the semester ends (in D5, substitute <code>CURDATE()</code>).
  </p>

  <h2>Required Coverage Checklist</h2>
  <table>
    <thead>
      <tr>
        <th>Required Query Type (D4 Rubric)</th>
        <th class="c">Min</th>
        <th class="c">Ours</th>
        <th>Queries</th>
      </tr>
    </thead>
    <tbody>
      {cov_trs}
    </tbody>
  </table>

  <h2>Query Index (Q1&ndash;Q14)</h2>
  <table class="wide">
    <thead>
      <tr>
        <th class="nw">Query</th>
        <th class="nw">D1 Req(s)</th>
        <th>Task</th>
        <th>Rubric Categories</th>
      </tr>
    </thead>
    <tbody>
      {idx_trs}
    </tbody>
  </table>

  <h2 class="section-break">Queries and Results (Q1&ndash;Q14)</h2>
  {"".join(q_sections)}
</body>
</html>
"""


def main() -> None:
    reset_db()
    mysql_ver = _exec_raw("SELECT VERSION();").splitlines()[1].strip()
    sql_text = QUERIES_SQL.read_text(encoding="utf-8")
    blocks = parse_query_blocks(sql_text)
    assert len(blocks) == len(QUERY_META), f"Expected {len(QUERY_META)} blocks, got {len(blocks)}"

    outputs = {}
    for meta in QUERY_META:
        qid = meta["id"]
        outputs[qid] = run_mysql_block(blocks[qid])
        print(f"[OK] {qid}: {len(outputs[qid])} result set(s), rows={[len(r) for _, r in outputs[qid]]}")

    restrict_err = test_restrict_error()
    print(f"[OK] ON DELETE RESTRICT verified: {restrict_err}")

    # Also verify full script runs cleanly end-to-end as one `mysql < queries.sql` invocation
    reset_db()
    _exec_raw(sql_text)
    print("[OK] Full queries.sql executed end-to-end with zero errors.")

    html_str = build_html(blocks, outputs, restrict_err, mysql_ver, REF_DATE)
    OUT_DIR.mkdir(exist_ok=True)
    OUT_HTML.write_text(html_str, encoding="utf-8")
    print(f"[OK] Wrote {OUT_HTML.relative_to(ROOT)}")

    # Headless Chrome/Edge, through the D3 build's helper; a throwaway profile keeps the user's browser out of it
    profile = tempfile.mkdtemp()
    try:
        chrome(profile, "--no-pdf-header-footer", f"--print-to-pdf={OUT_PDF}", OUT_HTML.as_uri())
    finally:
        shutil.rmtree(profile, ignore_errors=True)
    print(f"[OK] Wrote {OUT_PDF.relative_to(ROOT)} ({OUT_PDF.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
