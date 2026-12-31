"""Build the public research archive from validated, completed SEC snapshots."""
import csv
import json
import re
import shutil
from datetime import date, datetime, timezone
from decimal import Decimal
from pathlib import Path
from research import HEADER, PANEL
import issuers

ROOT = Path('research')
SITE = Path('_site')
BASE = 'https://abhinandansharma-git.github.io/paperpe-verify/'
REPO = 'https://github.com/abhinandansharma-git/paperpe-verify'
END = datetime(2027, 1, 29, 16, 15, tzinfo=timezone.utc)


def read(path):
    with path.open(encoding='utf-8', newline='') as f:
        reader = csv.reader(f)
        if next(reader) != HEADER:
            raise ValueError('Unexpected data schema')
        rows = list(reader)
    seen = set()
    for r in rows:
        if len(r) != 12 or r[1] != f'{PANEL[r[0]]:010d}' or tuple(r[:4]) in seen:
            raise ValueError('Invalid issuer or duplicate period')
        seen.add(tuple(r[:4]))
        start, end, earlier, later = [date.fromisoformat(r[i]) for i in (2, 3, 4, 8)]
        if not start < end <= earlier < later:
            raise ValueError('Invalid chronology')
        for i in (5, 9):
            acc = r[i+1]
            if not re.fullmatch(r'-?[0-9]+(?:\.[0-9]+)?', r[i]) or not re.fullmatch(r'\d{10}-\d{2}-\d{6}', acc):
                raise ValueError('Invalid filing')
            if r[i+2] != f"https://www.sec.gov/Archives/edgar/data/{int(r[1])}/{acc.replace('-', '')}/{acc}-index.html":
                raise ValueError('Invalid source')
    return rows


def changed(row):
    return Decimal(row[5]) != Decimal(row[9])


def chart(panel):
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 390" role="img" aria-labelledby="title">',
             '<title id="title">Annual diluted EPS comparisons by issuer. Gold indicates different values and blue indicates matching values.</title>',
             '<rect width="800" height="390" rx="18" fill="#101c2a"/>',
             '<g font-family="Arial,sans-serif" font-size="18" fill="#f6f6ed">',
             '<text x="30" y="38" font-weight="bold">Annual diluted EPS · filing comparisons</text>',
             '<text x="500" y="38" fill="#ffca74">● Different</text><text x="640" y="38" fill="#80c3e4">● Same</text>']
    groups = {k: [r for r in panel if r[0] == k] for k in PANEL}
    width = 515 / max(map(len, groups.values()))
    for i, (label, rows) in enumerate(sorted(groups.items(), key=lambda g: -sum(map(changed, g[1])))):
        y = 76 + 30*i
        n = sum(map(changed, rows))
        parts.append(f'<text x="30" y="{y}">{label}</text><text x="675" y="{y}">{n} of {len(rows)}</text>')
        for j in range(len(rows)):
            color = '#ffca74' if j < n else '#80c3e4'
            parts.append(f'<rect x="{120+j*width:.1f}" y="{y-15}" width="{width-4:.1f}" height="17" rx="3" fill="{color}"/>')
    return '\n'.join(parts + ['</g></svg>'])


def delta(rows, prior):
    if prior is None:
        return 'First archived snapshot. Future reports compare against the preceding snapshot.'
    def index(data):
        return {tuple(r[:4]): r[4:] for r in data}
    a, b = index(rows), index(prior)
    edits = sum(a[k] != b[k] for k in a.keys() & b.keys())
    return f'{len(a.keys()-b.keys())} added · {edits} updated · {len(b.keys()-a.keys())} removed since the preceding snapshot.'


def main():
    meta = json.loads((ROOT/'snapshot.json').read_text())
    day = date.fromisoformat(meta['as_of']).isoformat()
    panel = read(ROOT/'panel.csv')
    diff = read(ROOT/'comparisons.csv')
    if {r[0] for r in panel} != set(PANEL) or not diff or diff != list(filter(changed, panel)):
        raise ValueError('Incomplete or inconsistent downloads')
    archive = ROOT/'weekly'
    archive.mkdir(exist_ok=True)
    prior = sorted(f for f in archive.glob('*.csv') if f.stem < day)
    summary = delta(panel, read(prior[-1]) if prior else None)
    shutil.copyfile(ROOT/'panel.csv', archive/f'{day}.csv')
    weekly = f"""# SEC filing comparison · {day} UTC

{summary}

{len(diff)} of {len(panel)} comparable periods had different annual diluted EPS. {int(meta['excluded'])} ambiguous periods excluded.
The ten issuers include known split histories. Differences can reflect changes in share units.

[Full snapshot with filing links]({day}.csv) · [Method](../../CHECKLIST.md)
"""
    (archive/f'{day}.md').write_text(weekly, encoding='utf-8')
    svg = chart(panel)
    (ROOT/'chart.svg').write_text(svg, encoding='utf-8')
    SITE.mkdir(exist_ok=True)
    issuers.build(SITE, panel, day)
    directory = ''.join(
        f'<a href="{ticker.lower()}.html">{issuers.NOTES[ticker][0]} <small>{ticker} · {sum(changed(r) for r in panel if r[0] == ticker)} differences</small></a>'
        for ticker in sorted(PANEL, key=lambda t: issuers.NOTES[t][0]))
    for file in ('panel.csv', 'comparisons.csv', 'chart.svg'):
        shutil.copyfile(ROOT/file, SITE/file)
    shutil.copyfile('social.png', SITE/'social.png')
    (SITE/'panel.json').write_text(json.dumps([dict(zip(HEADER, r)) for r in panel], indent=2), encoding='utf-8')
    history = ''
    for f in sorted(archive.glob('*.md'), reverse=True):
        stamp = date.fromisoformat(f.stem)
        history += f'<li><a href="{REPO}/blob/main/research/weekly/{stamp}.md">{stamp} · report</a> &nbsp; <a href="{REPO}/raw/main/research/weekly/{stamp}.csv">CSV</a></li>'
    rows = ''
    for r in sorted(diff, key=lambda r: r[3], reverse=True):
        rows += f'<tr><th scope="row">{r[0]}</th><td>{r[3]}</td>'
        for i in (5, 9):
            rows += f'<td><a href="{r[i+2]}">${r[i]}<small>{r[i-1]}</small></a></td>'
        rows += '</tr>\n'
    page = Path('site.html').read_text(encoding='utf-8')
    for key, value in dict(base=BASE, repo=REPO, date=day, rows=rows, summary=summary, history=history, directory=directory,
                           count=len(diff), total=len(panel), skipped=int(meta['excluded']), chart=svg).items():
        page = page.replace('@@'+key+'@@', str(value))
    if '@@' in page:
        raise ValueError('Unresolved template')
    (SITE/'index.html').write_text(page, encoding='utf-8')
    locations = [BASE] + [BASE + ticker.lower() + '.html' for ticker in PANEL]
    entries = ''.join(f'<url><loc>{url}</loc><lastmod>{day}</lastmod></url>' for url in locations)
    (SITE/'sitemap.xml').write_text(f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{entries}</urlset>')
    path = Path('README.md')
    text = path.read_text(encoding='utf-8')
    if datetime.now(timezone.utc) >= END:
        text = re.sub('<!-- survey -->.*?<!-- end survey -->', 'The 30-day US$19 purchase-intent study closed on 29 January 2027. No payments were collected through the form.', text, flags=re.S)
        path.write_text(text, encoding='utf-8')
    print(day, len(panel), len(diff), summary)


if __name__ == '__main__':
    main()
