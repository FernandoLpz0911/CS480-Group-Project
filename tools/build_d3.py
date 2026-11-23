#!/usr/bin/env python3
"""Build docs/D3_schema.pdf and docs/m3/schema_diagram.png from docs/m3/D3_notes.md, schema.sql and data.sql.

    python3 tools/build_d3.py

Needs Chrome, Edge or Chromium for headless printing. The diagram is drawn from schema.sql itself. The build stops if
the table list or a constraint name in D3_notes.md disagrees with schema.sql, and prints the table rows to paste.
Appendix A is schema.sql in full; Appendix B is each INSERT in data.sql with its row count and first 3 rows.
"""
import html
import math
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NOTES, PDF, PNG = ROOT / 'docs/m3/D3_notes.md', ROOT / 'docs/D3_schema.pdf', ROOT / 'docs/m3/schema_diagram.png'
BROWSERS = [r'C:\Program Files\Google\Chrome\Application\chrome.exe',
            r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe',
            '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
            'google-chrome', 'chromium', 'chromium-browser', 'microsoft-edge']
TYPES = 'CHAR|VARCHAR|INT|SMALLINT|DATE|DATETIME|TEXT|DECIMAL|BOOLEAN'

# Diagram geometry. Boxes are hand-placed so foreign-key lines run through gaps, not through other boxes.
W, HEAD, ROW = 185, 24, 18
LAYOUT = {
    'member_email': (20, 160), 'member': (20, 300), 'national_event': (20, 470),
    'position_holding': (255, 10), 'event_lead': (255, 145), 'check_in': (255, 225), 'national_registration': (255, 430),
    'board_position': (490, 10), 'event': (490, 150), 'event_audience': (490, 430),
    'event_position': (725, 10), 'event_pillar': (725, 110), 'event_objective': (725, 200),
    'event_metric': (725, 290), 'cohost': (725, 420),
    'pillar': (960, 110), 'smart_objective': (960, 196), 'metric': (960, 300), 'organization': (960, 420),
}
SVG_STYLE = ('text{font:12px Arial,"Liberation Sans",sans-serif;fill:#111}'
             '.title{font-weight:bold;fill:#fff;text-anchor:middle}.pk{text-decoration:underline}'
             '.tag{fill:#666;font-size:10px;text-anchor:end}.red{fill:#b03a2e;font-size:10px;text-anchor:middle}')

CSS = """
@page { size: letter; margin: 0.8in 0.85in 0.75in;
  @bottom-center { content: counter(page) " / " counter(pages); font: 9pt "Times New Roman", serif; color: #444; } }
@page landscape { size: letter landscape; margin: 0.45in 0.5in 0.55in;
  @bottom-center { content: counter(page) " / " counter(pages); font: 9pt "Times New Roman", serif; color: #444; } }
body { font: 11pt/1.4 "Times New Roman", "Liberation Serif", serif; color: #111; }
h1 { font-size: 21pt; line-height: 1.2; margin: 0 0 6pt; }
h2 { font-size: 14pt; margin: 16pt 0 7pt; padding-bottom: 3pt; border-bottom: 1px solid #aaa; break-after: avoid; }
table { border-collapse: collapse; width: 100%; font-size: 9.5pt; margin: 4pt 0 10pt; }
th, td { border: 1px solid #bbb; padding: 3pt 6pt; text-align: left; vertical-align: top; }
th { background: #eee; }
tr { break-inside: avoid; }
code { font-family: Consolas, "Liberation Mono", "Courier New", monospace; font-size: 0.86em; }
section.landscape { page: landscape; break-before: page; }
section.landscape h2 { margin-top: 0; }
section.landscape svg { width: 100%; height: auto; }
section.landscape p { font-size: 10pt; margin: 4pt 0; }
section.appendix { break-before: page; }
pre { font: 7.5pt/1.3 Consolas, "Liberation Mono", "Courier New", monospace; white-space: pre-wrap; margin: 0; }
"""


def parse_schema(sql):
    """{table: {cols: [...], pk: [...], fks: [(col, table)], uniques: [[...]]}}, in file order."""
    tables = {}
    for name, body in re.findall(r'CREATE TABLE (\w+) \((.*?)\n\) ENGINE', sql, re.S):
        tables[name] = {
            'cols': re.findall(rf'^\s+(\w+)\s+(?:{TYPES})\b', body, re.M),
            'pk': re.search(r'PRIMARY KEY \(([^)]*)\)', body).group(1).split(', '),
            'fks': re.findall(r'FOREIGN KEY \((\w+)\)\s+REFERENCES (\w+)', body),
            'uniques': [u.split(', ') for u in re.findall(r'UNIQUE \(([^)]*)\)', body)],
        }
    assert len(tables) == 19 and sum(len(t['fks']) for t in tables.values()) == 21, 'schema.sql changed shape'
    return tables


def table_list_rows(tables):
    rows = []
    for name, t in tables.items():
        keys = ([f"PK ({', '.join(t['pk'])})"] + [f"UNIQUE ({', '.join(u)})" for u in t['uniques']]
                + [f'FK {col} → {ref}' for col, ref in t['fks']])
        rows.append(f"- `{name}({', '.join(t['cols'])})` {'; '.join(keys)}")
    return rows


def height(t):
    return HEAD + ROW * len(t['cols']) + 4


def crow_and_bars(x1, y1, x2, y2):
    """Child end (x1, y1): circle + crow's foot = zero or more. Parent end (x2, y2): two bars = exactly one."""
    d = math.hypot(x2 - x1, y2 - y1)
    ux, uy = (x2 - x1) / d, (y2 - y1) / d
    nx, ny = -uy, ux
    bx, by = x1 + 12 * ux, y1 + 12 * uy
    path = ''.join(f'M{bx:.1f},{by:.1f}L{x1 + s * 6 * nx:.1f},{y1 + s * 6 * ny:.1f}' for s in (-1, 0, 1))
    for k in (8, 13):
        px, py = x2 - k * ux, y2 - k * uy
        path += f'M{px + 6 * nx:.1f},{py + 6 * ny:.1f}L{px - 6 * nx:.1f},{py - 6 * ny:.1f}'
    return path, (x1 + 18 * ux, y1 + 18 * uy)


def draw_diagram(tables):
    lines, edges = [], {}  # edges: (parent, side) -> [(child anchor y, line index)], spread out after
    for child, t in tables.items():
        cx, cy = LAYOUT[child]
        cols = t['cols']
        for col, parent in t['fks']:
            px, py = LAYOUT[parent]
            ph = height(tables[parent])
            if px == cx:  # same column: vertical line between facing edges
                above = py < cy
                lines.append([cx + W / 2, cy if above else cy + height(t), px + W / 2, py + ph if above else py, child, col])
            else:  # FK row of the child -> facing edge of the parent
                right = px > cx
                y1 = cy + HEAD + ROW * cols.index(col) + ROW / 2
                lines.append([cx + W if right else cx, y1, px if right else px + W, None, child, col])
                edges.setdefault((parent, right), []).append((y1, len(lines) - 1))
    for (parent, _), ends in edges.items():
        py, ph = LAYOUT[parent][1], height(tables[parent])
        for k, (_, i) in enumerate(sorted(ends)):
            lines[i][3] = py + ph * (k + 1) / (len(ends) + 1)

    out = [f'<style>{SVG_STYLE}</style>']
    for x1, y1, x2, y2, child, col in lines:
        color = '#b03a2e' if (child, col) == ('event', 'main_organizer_uin') else '#555'
        path, (ox, oy) = crow_and_bars(x1, y1, x2, y2)
        out.append(f'<path d="M{x1:.1f},{y1:.1f}L{x2:.1f},{y2:.1f}{path}" stroke="{color}" fill="none" stroke-width="1.2"/>'
                   f'<circle cx="{ox:.1f}" cy="{oy:.1f}" r="3.5" fill="#fff" stroke="{color}" stroke-width="1.2"/>')
        if color != '#555':
            out.append(f'<text x="{(x1 + x2) / 2:.0f}" y="{(y1 + y2) / 2 - 7:.0f}" class="red">is main organizer of (1:N)</text>')
    for name, t in tables.items():
        x, y = LAYOUT[name]
        fks = {c for c, _ in t['fks']}
        single_uniques = {u[0] for u in t['uniques'] if len(u) == 1}
        out.append(f'<rect x="{x}" y="{y}" width="{W}" height="{height(t)}" fill="#fff" stroke="#1f3864"/>'
                   f'<rect x="{x}" y="{y}" width="{W}" height="{HEAD}" fill="#1f3864"/>'
                   f'<text x="{x + W / 2:.1f}" y="{y + 16}" class="title">{name}</text>')
        for i, col in enumerate(t['cols']):
            ty = y + HEAD + ROW * i + 13
            tags = [tag for tag, on in [('PK', col in t['pk']), ('FK', col in fks), ('UQ', col in single_uniques)] if on]
            cls = ' class="pk"' if col in t['pk'] else ''
            out.append(f'<text x="{x + 6}" y="{ty}"{cls}>{col}</text>')
            if tags:
                out.append(f'<text x="{x + W - 6}" y="{ty}" class="tag">{" ".join(tags)}</text>')
    vw = max(x for x, _ in LAYOUT.values()) + W + 20
    vh = max(y + height(tables[n]) for n, (_, y) in LAYOUT.items()) + 20
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {vw} {vh}" width="{vw}" height="{vh}">'
            f'<rect width="{vw}" height="{vh}" fill="#fff"/>' + ''.join(out) + '</svg>'), vw, vh


def inline(text):
    text = re.sub(r'`([^`]+)`', r'<code>\1</code>', html.escape(text, quote=False))
    return re.sub(r'\*\*([^*]+)\*\*', r'<strong>\1</strong>', text)


def md_to_html(md, svg):
    """The Markdown D3_notes.md uses: # headings, paragraphs, - lists, | tables |, `code`, **bold**.
    An image line puts its heading, the diagram and everything after it on a landscape page."""
    out, para, lines, i, landscape = [], [], md.splitlines(), 0, False

    def flush():
        if para:
            out.append(f'<p>{inline(" ".join(para))}</p>')
            para.clear()

    while i < len(lines):
        line = lines[i].strip()
        if line.startswith('|'):
            flush()
            rows = []
            while i < len(lines) and lines[i].startswith('|'):
                rows.append([c.strip() for c in lines[i].strip().strip('|').split('|')])
                i += 1
            head = ''.join(f'<th>{inline(c)}</th>' for c in rows[0])
            body = ''.join('<tr>' + ''.join(f'<td>{inline(c)}</td>' for c in r) + '</tr>' for r in rows[2:])
            out.append(f'<table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>')
            continue
        if line.startswith('- '):
            flush()
            items = []
            while i < len(lines) and lines[i].startswith('- '):
                items.append(f'<li>{inline(lines[i][2:])}</li>')
                i += 1
            out.append(f"<ul>{''.join(items)}</ul>")
            continue
        if line.startswith('#'):
            flush()
            level = len(line) - len(line.lstrip('#'))
            out.append(f'<h{level}>{inline(line[level:].strip())}</h{level}>')
        elif line.startswith('!['):
            flush()
            out.append(f'<section class="landscape">{out.pop()}{svg}')
            landscape = True
        elif line:
            para.append(line)
        else:
            flush()
        i += 1
    flush()
    return '\n'.join(out) + ('</section>' if landscape else '')


assert md_to_html('a `b` **c** & d', '') == '<p>a <code>b</code> <strong>c</strong> &amp; d</p>'


def appendices(sql, data):
    """Appendix A: schema.sql in full. Appendix B: data.sql's preamble, then each INSERT's row count and first 3 rows."""
    blocks = data.strip().split('\n\n')
    excerpt = [blocks[0]]
    for block in blocks[1:]:
        head, *rows = block.splitlines()
        assert head.startswith('INSERT INTO') and all(r.startswith('  (') for r in rows), f'unexpected block: {head}'
        excerpt.append(f'-- {head.split()[2]}: {len(rows)} rows, first 3 shown\n{head}\n' + '\n'.join(rows[:3])
                       + ('\n  ...' if len(rows) > 3 else ''))
    return (f'<section class="appendix"><h2>Appendix A: schema.sql</h2><pre>{html.escape(sql.strip())}</pre></section>'
            '<section class="appendix"><h2>Appendix B: data.sql (row counts and first rows)</h2>'
            f'<pre>{html.escape(chr(10).join(excerpt))}</pre></section>')


assert '-- t: 4 rows' in appendices('', 'USE x;\n\nINSERT INTO t (a) VALUES\n  (1),\n  (2),\n  (3),\n  (4);\n')


def chrome(profile, *args):
    exe = next((shutil.which(b) or b for b in BROWSERS if shutil.which(b) or Path(b).exists()), None)
    if not exe:
        sys.exit('Need Chrome, Edge or Chromium to print the PDF.')
    run = subprocess.run([exe, '--headless=new', '--disable-gpu', f'--user-data-dir={profile}', *args],
                         capture_output=True, text=True, timeout=120)
    if run.returncode:
        sys.exit(run.stderr)


def main():
    sys.stderr.reconfigure(encoding='utf-8')  # piped stderr on Windows is cp1252 and would print → as →
    sql = (ROOT / 'schema.sql').read_text(encoding='utf-8')
    notes = NOTES.read_text(encoding='utf-8')
    data = (ROOT / 'data.sql').read_text(encoding='utf-8')
    tables = parse_schema(sql)
    expected = table_list_rows(tables)
    if [line for line in notes.splitlines() if re.match(r'- `\w+\(', line)] != expected:
        sys.exit('docs/m3/D3_notes.md: the table list does not match schema.sql. Paste these rows:\n' + '\n'.join(expected))
    unknown = set(re.findall(r'\b(?:chk|uq|fk|trg)_\w+', notes)) - set(re.findall(r'\b(?:chk|uq|fk|trg)_\w+', sql))
    if unknown:
        sys.exit(f'docs/m3/D3_notes.md names constraints that schema.sql does not have: {sorted(unknown)}')

    svg, vw, vh = draw_diagram(tables)
    page = f'<!doctype html><meta charset="utf-8"><title>D3 Schema</title><style>{CSS}</style>\n{md_to_html(notes, svg)}{appendices(sql, data)}'
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        tmp = Path(tmp)
        (tmp / 'd3.html').write_text(page, encoding='utf-8')
        (tmp / 'diagram.svg').write_text(svg, encoding='utf-8')
        chrome(tmp / 'profile', '--no-pdf-header-footer', f'--print-to-pdf={PDF}', (tmp / 'd3.html').as_uri())
        chrome(tmp / 'profile', '--hide-scrollbars', '--force-device-scale-factor=2', f'--window-size={vw},{vh}',
               f'--screenshot={PNG}', (tmp / 'diagram.svg').as_uri())
    print(f'wrote {PDF.relative_to(ROOT)} and {PNG.relative_to(ROOT)}')


if __name__ == '__main__':
    main()
