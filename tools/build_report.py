#!/usr/bin/env python3
"""Build docs/final_report.pdf from docs/final_report.md, with schema.sql and queries.sql as appendices.

    python tools/build_report.py

Uses the D3 build's page style and its headless Chrome/Edge printing. The Markdown it reads: # headings, paragraphs,
- lists, | tables |, fenced ``` code blocks, ![caption](image path relative to docs/), `code`, **bold**.
"""
import html
import sys
import tempfile
from pathlib import Path

from build_d3 import CSS, ROOT, chrome, inline

SRC, PDF = ROOT / 'docs/final_report.md', ROOT / 'docs/final_report.pdf'
REPORT_CSS = """
h3 { font-size: 12pt; margin: 11pt 0 4pt; break-after: avoid; }
img { display: block; max-width: 100%; max-height: 2.9in; margin: 8pt auto 2pt; border: 1px solid #bbb; }
figure { margin: 0; break-inside: avoid; }
p.caption { font-size: 9.5pt; color: #444; text-align: center; margin: 0 0 10pt; }
pre.code { font-size: 8pt; background: #f5f5f5; border: 1px solid #ddd; padding: 5pt 7pt; margin: 4pt 0 10pt; break-inside: avoid; }
ul { margin: 4pt 0 8pt; padding-left: 18pt; } li { margin: 2pt 0; }
"""


def render(md):
    out, para, lines, i = [], [], md.splitlines(), 0

    def flush():
        if para:
            out.append(f'<p>{inline(" ".join(para))}</p>')
            para.clear()

    while i < len(lines):
        line = lines[i].strip()
        if line.startswith('```'):
            flush()
            end = next(j for j in range(i + 1, len(lines)) if lines[j].strip().startswith('```'))
            out.append(f'<pre class="code">{html.escape(chr(10).join(lines[i + 1:end]))}</pre>')
            i = end + 1
            continue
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
        if line.startswith('!['):
            flush()
            caption, src = line[2:-1].split('](')
            out.append(f'<figure><img src="{(ROOT / "docs" / src).as_uri()}" alt="{html.escape(caption)}">'
                       f'<p class="caption">{inline(caption)}</p></figure>')
        elif line.startswith('#'):
            flush()
            level = len(line) - len(line.lstrip('#'))
            out.append(f'<h{level}>{inline(line[level:].strip())}</h{level}>')
        elif line:
            para.append(line)
        else:
            flush()
        i += 1
    flush()
    return '\n'.join(out)


assert render('```\na < b\n```') == '<pre class="code">a &lt; b</pre>'
assert 'class="caption">Fig' in render('![Fig](x.png)') and render('a\nb') == '<p>a b</p>'


def main():
    sys.stderr.reconfigure(encoding='utf-8')
    body = render(SRC.read_text(encoding='utf-8'))
    appendix = ''.join(
        f'<section class="appendix"><h2>Appendix {letter}: {name}</h2>'
        f'<pre>{html.escape((ROOT / name).read_text(encoding="utf-8").strip())}</pre></section>'
        for letter, name in (('A', 'schema.sql'), ('B', 'queries.sql')))
    page = f'<!doctype html><meta charset="utf-8"><title>Final Report</title><style>{CSS}{REPORT_CSS}</style>\n{body}{appendix}'
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        (Path(tmp) / 'report.html').write_text(page, encoding='utf-8')
        chrome(Path(tmp) / 'profile', '--no-pdf-header-footer', f'--print-to-pdf={PDF}', (Path(tmp) / 'report.html').as_uri())
    print(f'wrote {PDF.relative_to(ROOT)}')


if __name__ == '__main__':
    main()
