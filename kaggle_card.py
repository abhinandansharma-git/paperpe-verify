"""Kaggle metadata for the single existing SEC dataset. No version creation here."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import Request, urlopen
import time

from publish import REPO, BASE, PANEL
from research import HEADER

REF = 'paperpe/paperpe-verify-annual-eps'
ID = 15064684
TAGS = ['finance', 'investing', 'business']
SOURCE = ('[SEC EDGAR Companyfacts](https://www.sec.gov/search-filings/edgar-application-programming-interfaces) '
          'annual 10-K and 10-K/A filings, us-gaap:EarningsPerShareDiluted in USD/shares. '
          f'[Reproduce the extraction]({REPO}/blob/main/research.py). Checked weekly. Files change only when observations change.')
FIELDS = ['Issuer label used in this study', 'Ten-digit SEC Central Index Key. Read as text.',
          'Fiscal period start, YYYY-MM-DD', 'Fiscal period end, YYYY-MM-DD']
for side in ('Earlier', 'Later'):
    FIELDS.extend([side + ' SEC filing date, YYYY-MM-DD', side + ' diluted EPS in USD per share',
                   side + ' accession number, kept as text', side + ' SEC filing index URL'])


def settings(ref, title, panel, diff, shared):
    apple = next(r for r in diff if r[0] == 'AAPL' and r[3] == '2018-09-29')
    card = f"""## Can a later 10-K change the EPS used in a backtest?

Compare annual diluted earnings per share across **{len(panel)} fiscal periods for {len(PANEL)} selected SEC filers in 11 sectors**. In **{len(diff)} periods** the two filings give different values. The selection includes known stock splits and cannot estimate the frequency of errors in the market.

[Browse coverage by sector]({REPO}/blob/main/research/README.md#coverage-by-sector). Sectors include technology, communication services, consumer discretionary, consumer staples, financials, healthcare, industrials, energy, materials, utilities and real estate.

For Apple’s 2018 fiscal year, the [earlier filing]({apple[7]}) reports USD {apple[5]} and the [later filing]({apple[11]}) reports USD {apple[9]}. Apple describes a four-for-one split in its [2020 annual report](https://www.sec.gov/Archives/edgar/data/320193/000032019320000096/aapl-20200926.htm). Pair prices and EPS on the same share basis before interpreting the difference.

[Python notebook for this dataset]({REPO}/blob/main/backtest-eps.ipynb) · [Illustrated filing check and optional business study](https://paperpe.in/verify?utm_source=kaggle&utm_campaign=verify19)

Run the notebook with this dataset attached or alongside a downloaded panel.csv. It uses only Python's standard library and compares a January 2019 decision with later disclosures.

[Check a row from your backtest]({REPO}#check-your-backtest) · [Explore the SEC filing pairs]({BASE})

## Try it in a Kaggle notebook

Attach this dataset as an input. Run the cell below to count changed periods by issuer. It only reads the local CSV, keeps leading zeros in CIKs and needs no network connection.

```python
from pathlib import Path
from decimal import Decimal
import csv
from collections import Counter

path = next(Path("/kaggle/input").rglob("paperpe-verify-annual-eps/panel.csv"))
with path.open(encoding="utf-8", newline="") as stream:
    rows = list(csv.DictReader(stream))
changed = [r for r in rows if Decimal(r["earlier_usd_per_share"]) != Decimal(r["later_usd_per_share"])]
print(len(changed), len(rows))
print(Counter(r["issuer_label"] for r in changed))
```

To study a specific year, compare each filing date with the date when your strategy needed the input. Check earlier earnings releases separately. The later observation may be unavailable at the time of a historical decision.

## Coverage and fields
""" + shared.split('## Coverage and fields', 1)[1].split('## Reproduce', 1)[0] + '## Source and reuse' + shared.split('## Source and reuse', 1)[1]
    fields = [dict(name=k, description=v) for k, v in zip(HEADER, FIELDS, strict=True)]
    resources = [dict(path=name, description=description, schema=dict(fields=fields))
                 for name, description in [('panel.csv', 'All comparable issuer periods, including matching EPS values.'),
                                           ('comparisons.csv', 'Periods with different EPS values, a subset of panel.csv. Do not append.')]]
    return dict(id=ref, title=title, subtitle='US SEC filing dates and earnings per share for point-in-time backtesting',
                description=card, licenses=[{'name':'unknown'}], keywords=TAGS, expectedUpdateFrequency='weekly',
                userSpecifiedSources=SOURCE, resources=resources, isPrivate=False)


def read_public():
    url = 'https://api.kaggle.com/v1/datasets/metadata/' + REF
    with urlopen(Request(url, headers={'Cache-Control':'no-cache'}), timeout=20) as response:
        doc = json.load(response)
    meta = doc.get('info', doc)
    if (meta.get('datasetId') != ID or meta.get('isPrivate') is not False or
            meta.get('ownerUser') != 'paperpe' or meta.get('datasetSlug') != REF.split('/')[1] or
            [x.get('name') for x in meta.get('licenses', [])] != ['unknown']):
        raise ValueError('Unexpected Kaggle dataset, visibility or license')
    return meta


def read_listing():
    # The metadata endpoint can lag the data page after an accepted update.
    url = 'https://www.kaggle.com/api/v1/datasets/view/' + REF
    with urlopen(Request(url, headers={'Cache-Control':'no-cache'}), timeout=20) as response:
        page = json.load(response)
    if (page.get('id') != ID or page.get('ref') != REF or page.get('isPrivate') is not False
            or page.get('licenseName','').lower() != 'unknown'):
        raise ValueError('Unexpected public Kaggle listing')
    return dict(page, keywords=[tag['name'] for tag in page['tags']])


def card_matches(meta, desired):
    def clean(text):
        return (text or '').replace('\r\n', '\n').strip()
    return (all(clean(meta.get(k)) == clean(desired[k]) for k in
                ('title','subtitle','description')) and
            set(TAGS).issubset(meta.get('keywords', [])))


def equivalent(meta, desired):
    return (card_matches(meta, desired) and meta.get('expectedUpdateFrequency') == 'weekly'
            and meta.get('userSpecifiedSources','').strip() == SOURCE)


def check_details(meta, desired, api=None):
    if api is not None and not equivalent(meta, desired):
        with TemporaryDirectory() as tmp:
            info = json.loads(Path(api.dataset_metadata(REF, tmp)).read_text(encoding='utf-8'))
            meta = info.get('info', info)
    columns = {f.get('name'): len(f.get('columns', [])) for f in meta.get('data', [])}
    if equivalent(meta, desired) and all(columns.get(n) == len(HEADER) for n in ('panel.csv','comparisons.csv')):
        print('Kaggle source, weekly cadence and field dictionary verified.')
    else:
        print('::warning::Extended Kaggle metadata not confirmed. Public card verified separately. No repeat edit.')


def sync(api, path, meta):
    desired = json.loads((path/'dataset-metadata.json').read_text(encoding='utf-8'))
    if desired['id'] != REF or desired.get('isPrivate') is not False:
        raise ValueError('Incorrect Kaggle target')
    listed = read_listing()
    if card_matches(listed, desired):
        check_details(meta, desired, api)
        print('Public Kaggle description and tags verified. No edit needed.')
        return
    if equivalent(meta, desired):
        raise RuntimeError('Kaggle listing out of sync. Preserve existing metadata.')
    with TemporaryDirectory() as tmp:
        saved = json.loads(Path(api.dataset_metadata(REF, tmp)).read_text(encoding='utf-8'))
        saved = saved.get('info', saved)
        if saved.get('collaborators') or saved.get('isPrivate') or saved.get('is_private'):
            raise ValueError('Unexpected permissions. Preserve existing Kaggle settings.')
    api.dataset_metadata_update(REF, str(path))
    for wait in (0, 6, 15, 30, 45):
        if wait:
            time.sleep(wait)
        if card_matches(read_listing(), desired):
            check_details(read_public(), desired, api)
            print('Kaggle public study links and tags verified.')
            return
    raise RuntimeError('Kaggle listing not yet verified. Check public metadata before retrying.')
