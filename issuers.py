"""Issuer notes and accessible filing tables. Input is the validated panel from publish.read."""
from datetime import date
from decimal import Decimal
from html import escape

from research import PANEL, SECTOR, NAMES

BASE = 'https://abhinandansharma-git.github.io/paperpe-verify/'
REPO = 'https://github.com/abhinandansharma-git/paperpe-verify'
# Each note refers to one period in the linked table. Hide it if the underlying pair changes.
NOTES = {
    'AAPL': ('Apple', '2018-09-29', '11.91', '2.98', 'Check the share count',
             'Dividing 11.91 by four gives 2.9775. Rounded to cents, this matches the later value. '
             'The <a href="https://www.sec.gov/Archives/edgar/data/320193/000032019320000096/aapl-20200926.htm">2020 annual report</a> describes a four-for-one split. '
             'Use the same share basis for the price and earnings in a historical price-to-earnings calculation.'),
    'MSFT': ('Microsoft', '2016-06-30', '2.10', '2.56', 'Trace an upward revision',
             'The later filing reports 46 cents more per diluted share for the same year. '
             'Check the notes on revenue recognition and comparative reporting alongside the income statement. A simple share-split adjustment would need independent evidence.'),
    'NVDA': ('NVIDIA', '2023-01-29', '1.74', '0.17', 'Allow for rounding',
             'A tenfold adjustment would turn 1.74 into 0.174. The displayed 0.17 is consistent with that calculation. '
             'A rule demanding an exact ratio of ten would miss this pair. Check the share-count notes before assigning a cause.'),
    'AMZN': ('Amazon', '2021-12-31', '64.81', '3.24', 'Reconcile a large change in scale',
             'The later figure multiplied by twenty gives 64.80, one cent below the earlier figure. '
             'Test for rounding on the smaller number before multiplying it back. Using the rounded number can introduce a residual even when the underlying values agree.'),
    'GOOGL': ('Alphabet', '2021-12-31', '112.20', '5.61', 'Keep issuer and share class separate',
              'The earlier value is exactly twenty times the later value. Both observations belong to one SEC issuer. '
              'This table uses GOOGL as a label. When joining to market prices, map the share class explicitly and avoid counting the same issuer twice.'),
    'TSLA': ('Tesla', '2019-12-31', '-4.92', '-0.98', 'Preserve the sign on losses',
             'Both filings show a loss. Dividing the earlier figure by five gives −0.984, which rounds to −0.98. '
             'Keep the negative sign when rescaling. A smaller loss per share for the same fiscal period does not establish an improvement in operating results.'),
    'NFLX': ('Netflix', '2024-12-31', '19.83', '1.98', 'Separate the fiscal year from the filing year',
             'The 2024 observation appears in annual reports filed in different calendar years. '
             'For a backtest dated in 2025, exclude any report filed in 2026. Check whether an earlier public release separately disclosed the value on the desired share basis.'),
    'WMT': ('Walmart', '2023-01-31', '4.27', '1.42', 'Match the January year-end',
            'The period ending January 2023 contains eleven months of 2022. Joining on the calendar year alone can misalign this observation with December reporters. '
            'Compare the exact start and end dates first, then check the roughly threefold change in scale.'),
    'AVGO': ('Broadcom', '2023-10-29', '32.98', '3.30', 'Align fiscal weeks',
             'The year runs from 31 October 2022 through 29 October 2023, exactly 52 weeks inclusive. '
             'A filter requiring 365 days would drop this pair before the comparison even starts. Inspect the dates when extending the analysis to other fiscal calendars.'),
    'CMG': ('Chipotle Mexican Grill', '2023-12-31', '44.34', '0.89', 'Test the rounding interval',
            'Dividing 44.34 by fifty gives 0.8868, which rounds to 0.89. Multiplying 0.89 back by fifty gives 44.50. '
            'That 16-cent gap shows how rounding can grow when reversing a large scaling factor.'),
}


def money(raw):
    value = Decimal(raw)
    amount = format(abs(value), 'f')
    whole, _, fraction = amount.partition('.')
    return ('−' if value < 0 else '') + '$' + whole + '.' + fraction.ljust(2, '0')


def differs(r):
    return Decimal(r[5]) != Decimal(r[9])


def filing(r, i):
    return (f'<td><strong>{money(r[i])}</strong><br>'
            f'<a href="{escape(r[i+2], quote=True)}" aria-label="SEC filing dated {r[i-1]} for period ending {r[3]}">{r[i-1]}</a></td>')


def render(symbol, rows, day):
    name, period, first, last, heading, note = NOTES.get(symbol, (NAMES[symbol], None, None, None, '', ''))
    name = escape(name)
    count = sum(map(differs, rows))
    case = next((r for r in rows if differs(r)), rows[0])
    check = (f'For {case[3]}, does your export show {money(case[5])} or {money(case[9])}? '
             'Check which filing was available and whether share units match.' if count else
             f'The two figures agree for {case[3]}. Check whether your export used a date before the earlier filing.')
    title = f'{name} ({symbol}) diluted EPS history across SEC filings'
    description = (f'Compare {len(rows)} annual periods for {name} from {rows[-1][3]} to {rows[0][3]}. '
                   f'View both filing dates, diluted earnings per share and SEC links for each period.')
    example = ''
    body = []
    for r in rows:
        status = 'Different' if differs(r) else 'Same'
        body.append(f'<tr><th scope="row">{r[3]}<small>From {r[2]}</small></th>'
                    f'{filing(r, 5)}{filing(r, 9)}<td>{status}</td></tr>')
        if r[3] == period and Decimal(r[5]) == Decimal(first) and Decimal(r[9]) == Decimal(last):
            gap = (date.fromisoformat(r[8])-date.fromisoformat(r[4])).days
            example = f"""<section><h2>{heading}</h2>
<p>For the year ended <strong>{period}</strong>, {name} reported
<a href="{r[7]}">{money(first)} on {r[4]}</a> and
<a href="{r[11]}">{money(last)} on {r[8]}</a>. These filings are {gap} days apart.</p>
<p>{note}</p></section>"""
    url = 'https://paperpe.in/verify/' + symbol.lower()
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title} | PaperPe Verify</title><link rel="canonical" href="{url}">
<meta name="description" content="{description}">
<meta property="og:title" content="{title}"><meta property="og:description" content="{description}">
<meta property="og:url" content="{url}"><meta property="og:type" content="article">
<meta property="og:image" content="{BASE}social.png"><meta name="twitter:card" content="summary_large_image">
<style>
*{{box-sizing:border-box}}body{{margin:0;font:17px/1.55 system-ui,sans-serif;background:#f6f5ef;color:#122337}}
header{{background:#101c2a;color:white}}nav,main,footer,.intro{{max-width:960px;padding:22px 4%;margin:auto}}
nav,footer{{display:flex;justify-content:space-between;gap:14px;flex-wrap:wrap}}nav{{border-bottom:1px solid #506074}}
a{{color:#095979;text-underline-offset:4px}}header a,header strong{{color:#ffca74}}
h1,h2{{font:normal clamp(34px,5vw,56px)/1.07 Georgia,serif;margin:16px 0}}h2{{font-size:30px}}p{{max-width:72ch}}
section{{padding:2px 0 15px}}table{{width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums}}
caption{{text-align:left;padding-bottom:12px}}th,td{{text-align:right;padding:10px 6px;border-bottom:1px solid #cbd3da}}
th:first-child{{text-align:left}}thead{{background:#153147;color:white}}small{{display:block;font-weight:normal}}
tbody tr:hover{{background:white}}.scroll{{overflow-x:auto}}:focus-visible{{outline:3px solid #ce7100;outline-offset:2px}}
@media(max-width:610px){{table{{font-size:clamp(11px,3vw,14px)}}th,td{{padding:10px 3px}}small{{font-size:inherit}}}}
</style></head>
<body><header><nav><a href="./">← PaperPe Verify</a><a href="panel.csv" download>Full panel CSV ↓</a></nav>
<div class="intro">{symbol} · {SECTOR[symbol]} · CIK {rows[0][1]} · {day} UTC
<h1>{name} diluted EPS history</h1>
<p>The earliest and latest annual filings show different diluted earnings per share in
<strong>{count} of {len(rows)} comparable periods</strong>. The sample covers fiscal years ending from {rows[-1][3]} to {rows[0][3]}.</p>
</div></header><main><a href="{url}">View {symbol} on PaperPe Verify</a>{example}
<section><h2>Using {symbol} in a backtest?</h2><p>{check}</p>
<a href="https://paperpe.in/verify?utm_source=issuer&amp;utm_campaign=verify19&amp;utm_medium={symbol}">See an example and the US$19 business study</a> · Proposed report only. No upload or payment.</section>
<section><h2>Compare annual reports</h2>
<div class="scroll" role="region" aria-label="Filing comparisons" tabindex="0"><table>
<caption>{symbol} · USD per diluted share. Select a filing date to open the SEC index.</caption>
<thead><tr><th scope="col">Period end</th><th scope="col">Earliest EPS</th><th scope="col">Latest EPS</th><th scope="col">Result</th></tr></thead>
<tbody>{''.join(body)}</tbody></table></div></section>
<section><h2>How to read this history</h2>
<p>Each row matches the same fiscal dates in at least two 10-K or 10-K/A filings. We compare the first and last eligible SEC Companyfacts values. Intermediate values can differ even if both endpoints match.</p>
<p>A filing date alone cannot establish when investors first knew a figure. Check earnings releases, share adjustments and accounting disclosures before interpreting a difference.</p>
<a href="{REPO}/blob/main/CHECKLIST.md">Reproduce the comparison</a></section></main>
<footer><a href="./">Explore all {len(PANEL)} issuers</a><a href="https://huggingface.co/datasets/Paperpe/paperpe-verify-annual-eps">Compare EPS in the Hugging Face viewer</a><a href="https://www.kaggle.com/datasets/paperpe/paperpe-verify-annual-eps">Run the EPS example on Kaggle</a><a href="{REPO}#the-proposed-report">About the PaperPe Verify study</a></footer></body></html>
"""


def build(site, panel, day):
    stamp = date.fromisoformat(day).isoformat()
    for symbol in PANEL:
        rows = sorted((r for r in panel if r[0] == symbol), key=lambda r: r[3], reverse=True)
        if not rows:
            raise ValueError(f'Missing panel for {symbol}')
        (site / f'{symbol.lower()}.html').write_text(render(symbol, rows, stamp), encoding='utf-8')
