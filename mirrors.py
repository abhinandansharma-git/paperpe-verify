"""Publish only validated public EPS facts. No paid compute or interactive login."""
import argparse
import csv
import hashlib
import io
import json
import os
import re
import sys
import tempfile
import time
from pathlib import Path
from urllib.error import URLError
from urllib.request import Request, urlopen

from publish import BASE, PANEL, REPO, ROOT, changed, read
from research import HEADER, coverage
import kaggle_card

SLUG = "paperpe-verify-annual-eps"
TITLE = "Annual diluted EPS across US 10-K filings"
SUBTITLE = "Compare earlier and later SEC observations for the same fiscal year"
FILES = ("panel.csv", "comparisons.csv")
HUB_FILES = (*FILES, 'panel.jsonl', 'comparisons.jsonl', 'README.md')
CARD = f"""# {TITLE}

How can two annual reports give different earnings per share for the same fiscal year?
Use the paired filing dates to investigate how historical series evolve. For example,
Apple's 2018 diluted EPS of $11.91 appears as $2.98 on a later share basis after a
four-for-one split. That difference alone is not evidence of a reporting error.

## Coverage and fields

- `panel.csv` includes all comparable annual periods. `comparisons.csv` is the subset
  with different earlier and later amounts. Do not concatenate the files.
- [Company directory and sector mapping]({REPO}/blob/main/companies.csv) covers 100 SEC filers across
  11 broad PaperPe sectors. Join on the ten-digit CIK as text. Selected current filers,
  including known split histories, cannot estimate market-wide revision rates.
- Each row identifies one issuer (`issuer_label`, ten-digit `cik`) and fiscal period
  (`start`, `end`). Keep identifiers as strings to preserve leading zeros.
- For both `earlier_` and `later_`, `filed` is a filing date, `usd_per_share` is
  diluted EPS in USD per share, `accession` identifies the filing, and `link` opens
  its SEC filing index. All dates are YYYY-MM-DD.

## Method and limitations

PaperPe Verify compares the earliest and latest eligible 10-K or 10-K/A filings
in SEC Companyfacts for us-gaap:EarningsPerShareDiluted in USD/shares. Periods
span 350–380 days and end in 2014 or later. We skip conflicting values per
filing and same-day ties. We require at least two distinct filing dates.
Changes between the endpoints can be missed. The filing date alone does not
tell you when a number first became public. Check original earnings releases,
units and corporate actions before using these rows in a backtest.

## Reproduce

```python
import csv
from decimal import Decimal

with open("panel.csv", encoding="utf-8", newline="") as stream:
    rows = list(csv.DictReader(stream))
different = [r for r in rows if Decimal(r["earlier_usd_per_share"]) != Decimal(r["later_usd_per_share"])]
print(len(different), len(rows))
```

[Source code]({REPO}) · [Weekly reports and historical snapshots]({BASE}).
Mirrors update only when the data or documentation changes.

## Source and reuse

Source: [US Securities and Exchange Commission, Companyfacts API](https://www.sec.gov/search-filings/edgar-application-programming-interfaces).
See [SEC Website Dissemination](https://www.sec.gov/about/privacy-information)
for redistribution terms. Please cite the SEC and include the filing accessions.
Only factual observations and links are included. No rights in third-party documents
or logos are granted. Independent research, unaffiliated with the SEC.
"""
FRONT = """---
pretty_name: US SEC 10-K diluted EPS for backtesting across filing dates
size_categories:
- @@size@@
language:
- en
tags:
- finance
- sec-filings
- financial-data
- backtesting
- earnings-per-share
- sec-edgar
- companyfacts
- point-in-time
- look-ahead-bias
- stock-splits
- tabular
configs:
- config_name: panel
  default: true
  data_files:
  - split: train
    path: panel.jsonl
- config_name: differences
  data_files:
  - split: train
    path: comparisons.jsonl
dataset_info:
"""


def hub_card(ref, panel, diff):
    # Keep zero-padded SEC identifiers intact in the Hub viewer and load_dataset.
    features = "".join(f"  - name: {name}\n    dtype: {'float64' if name.endswith('_usd_per_share') else 'string'}\n"
                       for name in HEADER)
    schema = "".join(f"- config_name: {config}\n  features:\n{features}" for config in ('panel', 'differences'))
    example = next(r for r in diff if r[0] == 'AAPL' and r[3] == '2018-09-29')
    return FRONT.replace('@@size@@', '1K<n<10K' if len(panel)>=1000 else 'n<1K') + schema + f"""---
# SEC 10-K diluted EPS for backtesting

Compare **{len(panel)} fiscal periods across {len(PANEL)} SEC filers in 11 sectors**. For **{len(diff)} periods**,
the earliest and latest eligible filings report different diluted earnings per share.
This selected sample includes stock splits. It cannot measure a market-wide error rate.

| Apple fiscal 2018 | Filing date | Diluted EPS |
| --- | --- | ---: |
| [Earlier 10-K]({example[7]}) | {example[4]} | USD {example[5]} |
| [Later 10-K]({example[11]}) | {example[8]} | USD {example[9]} |

Which value would you pair with a 2018 stock price? Check the share basis first.
Apple's [2020 annual report](https://www.sec.gov/Archives/edgar/data/320193/000032019320000096/aapl-20200926.htm)
describes the four-for-one split. A later adjusted EPS alone does not prove look-ahead bias.

[Reproduce the split and cutoff example in Python]({REPO}/blob/main/backtest-eps.ipynb) · [Illustrated filing check and optional business study](https://paperpe.in/verify?utm_source=huggingface&utm_campaign=verify19)

**[Check a row in your own backtest]({REPO}#check-your-backtest)** · [Explore all {len(PANEL)} companies]({BASE}) · [Audit checklist]({REPO}/blob/main/CHECKLIST.md)

## Companies by sector

| PaperPe sector | Issuer labels |
| --- | --- |
{coverage()}

## Load the panel in Python

```python
from datasets import load_dataset

panel = load_dataset("{ref}", "panel", split="train")
changes = panel.filter(lambda row: row["earlier_usd_per_share"] != row["later_usd_per_share"])
print(len(changes), len(panel))
for row in changes:
    if str(row["cik"]).zfill(10) == "0000320193" and str(row["end"])[:10] == "2018-09-29":
        print(row["earlier_filed"], row["later_filed"], row["earlier_link"], row["later_link"])
```

The viewer uses JSON Lines copies of the CSV tables to preserve leading zeros in CIKs.
The viewer may append midnight to calendar dates. This is a display convention, not a filing time.
Use one format per table. Choose the `differences` configuration for the prefiltered subset. Both use the
`train` split as a table label. For time-based research, choose a cutoff and
verify the publication time independently. The pairs alone cannot reconstruct every historical vintage.

## Coverage and fields
""" + CARD.split('## Coverage and fields', 1)[1]


def ref_for(owner):
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}", owner):
        raise ValueError("Invalid dataset owner")
    return f"{owner}/{SLUG}"


def encode(rows):
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(HEADER)
    writer.writerows(rows)
    return out.getvalue().encode("utf-8")


def package(platform, owner, folder):
    ref = ref_for(owner)
    if any(folder.iterdir()):
        raise ValueError("Staging directory must be empty")
    panel, diff = (read(ROOT / f) for f in FILES)
    if {r[0] for r in panel} != set(PANEL) or not diff or diff != list(filter(changed, panel)):
        raise ValueError("Incomplete or inconsistent snapshot")
    data = dict(zip(FILES, (encode(panel), encode(diff))))
    for name, body in data.items():
        (folder / name).write_bytes(body)
    if platform == "huggingface":
        # JSON strings preserve CIK padding before the Hub infers column types.
        for name, rows in (('panel.jsonl', panel), ('comparisons.jsonl', diff)):
            lines = (json.dumps({k: float(v) if k.endswith('_usd_per_share') else v
                                 for k, v in zip(HEADER, row)}, separators=(',', ':')) for row in rows)
            data[name] = ('\n'.join(lines)+'\n').encode('utf-8')
            (folder/name).write_bytes(data[name])
        (folder / "README.md").write_bytes(hub_card(ref, panel, diff).encode("utf-8"))
    elif platform == "kaggle":
        meta = kaggle_card.settings(ref, TITLE, panel, diff, CARD)
        (folder / "dataset-metadata.json").write_text(json.dumps(meta), encoding="utf-8")
    else:
        raise ValueError("Unknown destination")
    return data


def version_note(data):
    # Version 2 was byte-verified before switching to metadata-only validation.
    hashes = {name: hashlib.sha256(data[name]).hexdigest() for name in FILES}
    if hashes == {
        'panel.csv': '28e5d0106824bb77c8934d0278c1c7aa7c0895518d0f113f47704b7c886f3b7f',
        'comparisons.csv': '37ba2f47d2b2247bf1f2b5eebfc6c1b51a3d90ac894215d0a1f1d37935e79560'
    }:
        return 'Refresh annual diluted EPS panel 28e5d0106824'
    payload = json.dumps(hashes, sort_keys=True).encode()
    return 'PaperPe CSV pair SHA256 ' + hashlib.sha256(payload).hexdigest()


def kaggle_matches(ref, data):
    if ref != kaggle_card.REF:
        raise ValueError('Unexpected dataset')
    listing = kaggle_card.read_listing()
    latest = max(listing['versions'], key=lambda v: v['versionNumber'])
    if (latest['versionNumber'] != listing['currentVersionNumber']
            or latest.get('status') != 'Ready'
            or latest.get('versionNotes') != version_note(data)
            or listing.get('totalBytes') != sum(map(len,data.values()))):
        return False
    url = 'https://api.kaggle.com/v1/datasets/list/' + ref
    with urlopen(Request(url, headers={'Cache-Control':'no-cache'}), timeout=15) as r:
        listing = json.load(r)
    files = listing['datasetFiles']
    return (not listing.get('nextPageToken') and len(files)==len(FILES)
            and {x['name']:x['totalBytes'] for x in files} == {n:len(data[n]) for n in FILES})


def hub_matches(ref, data):
    # Compare public Git blob IDs without making the publisher download its own dataset.
    url = f"https://huggingface.co/api/datasets/{ref}/tree/main"
    with urlopen(Request(url, headers={"Cache-Control": "no-cache"}), timeout=15) as r:
        files = {item["path"]: item for item in json.load(r)}
    for name, body in data.items():
        item = files.get(name, {})
        if item.get("lfs"):
            if item["lfs"]["oid"] != hashlib.sha256(body).hexdigest():
                return False
        elif item.get("oid") != hashlib.sha1(f"blob {len(body)}\0".encode()+body, usedforsecurity=False).hexdigest():
            return False
    return True


def verify(platform, ref, data):
    # Anonymous requests only. Retry indexing delays, never retry a write.
    waits = (0, 8, 16, 30, 45, 60)
    if platform == 'kaggle':
        waits += (60, 90, 120, 180)
    for wait in waits:
        if wait:
            time.sleep(wait)
        try:
            if (hub_matches(ref, data) if platform == 'huggingface' else
                    kaggle_matches(ref, data)):
                print(platform, ref, "Public metadata verified.")
                return
        except (URLError, TimeoutError, ValueError):
            pass
    raise RuntimeError("Public files unavailable or out of sync")


def kaggle(ref, path, data):
    from kaggle import api
    if ref != kaggle_card.REF:
        raise ValueError("Existing PaperPe Kaggle dataset required")
    meta = kaggle_card.read_public()
    if api.dataset_status(ref).lower() not in ("ready", "complete", "completed"):
        raise RuntimeError("Existing dataset is not ready")
    listed = api.dataset_list_files(ref)
    if listed.error_message or listed.next_page_token or {f.name for f in listed.files} != set(FILES):
        raise ValueError("Existing dataset has other files")
    note = version_note(data)
    # Version history can advance before the default public downloads switch.
    listing = kaggle_card.read_listing()
    latest = max(listing['versions'], key=lambda v: v['versionNumber'])
    if latest.get('versionNotesNullable', latest.get('versionNotes')) == note:
        verify('kaggle', ref, data)
        kaggle_card.sync(api, path, kaggle_card.read_public())
        return
    if latest['versionNumber'] != listing['currentVersionNumber']:
        raise RuntimeError('Kaggle is switching versions. No upload attempted.')
    prior = latest.get('versionNotes', '')
    legacy = latest['versionNumber'] == 2 and prior == 'Refresh annual diluted EPS panel 28e5d0106824'
    if not legacy and not re.fullmatch(r'PaperPe CSV pair SHA256 [0-9a-f]{64}', prior):
        raise RuntimeError('Unrecognised version. No upload attempted.')
    result = api.dataset_create_version(str(path), note,
                                        quiet=True, convert_to_csv=False)
    if result.status.lower() != "ok":
        raise RuntimeError("Kaggle did not accept the version")
    verify('kaggle', ref, data)
    kaggle_card.sync(api, path, kaggle_card.read_public())


def huggingface(ref, path):
    from huggingface_hub import HfApi

    api = HfApi(token=os.environ["HF_TOKEN"])
    if api.whoami()["name"] != ref.split("/")[0]:
        raise ValueError("Unexpected Hugging Face account")
    if not api.repo_exists(ref, repo_type="dataset"):
        raise ValueError("Existing Hugging Face dataset required")
    info = api.dataset_info(ref)
    existing = {f.rfilename for f in info.siblings}
    if info.private or existing.difference({*HUB_FILES, ".gitattributes"}):
        raise ValueError("Unexpected target repository")
    if "README.md" in existing:
        if not all(name in existing for name in FILES):
            raise ValueError("Missing files on existing repository")
        if hub_matches(ref, {name: (path/name).read_bytes() for name in HUB_FILES}):
            print("Hugging Face data and card unchanged.")
            return
    api.upload_folder(repo_id=ref, repo_type="dataset", folder_path=str(path),
                      allow_patterns=list(HUB_FILES), parent_commit=info.sha,
                      commit_message="Publish validated annual diluted EPS comparisons")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target", choices=["check", "kaggle", "huggingface"])
    args = parser.parse_args()
    for platform, prefix in (("kaggle", "KAGGLE"), ("huggingface", "HF")):
        if args.target not in ("check", platform):
            continue
        checking = args.target == "check"
        owner = "offline" if checking else os.environ[prefix + "_USERNAME"]
        ref = ref_for(owner)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)
            data = package(platform, owner, path)
            if checking:
                print(platform, "package validated", sorted(p.name for p in path.iterdir()))
                continue
            if platform == "kaggle":
                if not os.environ.get("KAGGLE_API_TOKEN"):
                    raise RuntimeError("Missing Kaggle access token")
                kaggle(ref, path, data)
                continue
            else:
                if ref != "Paperpe/paperpe-verify-annual-eps":
                    raise ValueError("Unexpected dataset")
                huggingface(ref, path)
                data["README.md"] = (path / "README.md").read_bytes()
            verify(platform, ref, data)


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        # Avoid dumping request URLs, headers or provider response bodies in public logs.
        status = getattr(getattr(exc, "response", None), "status_code", None)
        frames = []
        trace = exc.__traceback__
        while trace:
            if trace.tb_frame.f_code.co_filename == __file__:
                frames.append(f"{trace.tb_frame.f_code.co_name}:{trace.tb_lineno}")
            trace = trace.tb_next
        code = f" HTTP {status}" if isinstance(status, int) else ""
        sys.exit(f"Mirror failed ({type(exc).__name__}{code}) in {' > '.join(frames)}. Check permissions, source files and public indexing.")
