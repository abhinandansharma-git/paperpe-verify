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
import zipfile
from pathlib import Path
from urllib.error import URLError
from urllib.request import Request, urlopen

from publish import BASE, PANEL, REPO, ROOT, changed, read
from research import HEADER

SLUG = "paperpe-verify-annual-eps"
TITLE = "Annual diluted EPS across US 10-K filings"
SUBTITLE = "Compare earlier and later SEC observations for the same fiscal year"
FILES = ("panel.csv", "comparisons.csv")
CARD = f"""# {TITLE}

How can two annual reports give different earnings per share for the same fiscal year?
Use the paired filing dates to investigate how historical series evolve. For example,
Apple's 2018 diluted EPS of $11.91 appears as $2.98 on a later share basis after a
four-for-one split. That difference alone is not evidence of a reporting error.

## Coverage and fields

- `panel.csv` includes all comparable annual periods. `comparisons.csv` is the subset
  with different earlier and later amounts. Do not concatenate the files.
- Issuer labels are {', '.join(PANEL)}. The panel deliberately includes split histories
  and cannot estimate market-wide revision rates.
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
pretty_name: Annual diluted EPS across US 10-K filings
language:
- en
tags:
- finance
- sec-filings
- financial-data
- backtesting
configs:
- config_name: panel
  default: true
  data_files:
  - split: train
    path: panel.csv
- config_name: differences
  data_files:
  - split: train
    path: comparisons.csv
---
"""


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
        (folder / "README.md").write_bytes((FRONT + CARD).encode("utf-8"))
    elif platform == "kaggle":
        meta = dict(id=ref, title=TITLE, subtitle=SUBTITLE, description=CARD,
                    licenses=[{"name": "unknown"}])
        (folder / "dataset-metadata.json").write_text(json.dumps(meta), encoding="utf-8")
    else:
        raise ValueError("Unknown destination")
    return data


def download(platform, ref, name):
    url = (f"https://huggingface.co/datasets/{ref}/resolve/main/{name}"
           if platform == "huggingface" else
           f"https://api.kaggle.com/v1/datasets/download/{ref}/{name}")
    with urlopen(Request(url, headers={"User-Agent": "PaperPe-Verify/1.0", "Cache-Control": "no-cache"}),
                 timeout=12) as response:
        payload = response.read(2_000_000)
    if payload.startswith(b"PK"):
        with zipfile.ZipFile(io.BytesIO(payload)) as z:
            if z.namelist() != [name] or z.getinfo(name).file_size > 2_000_000:
                raise ValueError("Unexpected archive")
            payload = z.read(name)
    if not payload.startswith((",".join(HEADER) + "\n").encode()):
        raise ValueError("Unexpected public dataset")
    return payload


def verify(platform, ref, data):
    # Anonymous requests only. Retry indexing delays, never retry a write.
    for wait in (0, 8, 16, 30, 45, 60):
        if wait:
            time.sleep(wait)
        try:
            if all(download(platform, ref, n) == data[n] for n in FILES):
                print(platform, ref, "Both public CSV files verified.")
                return
        except (URLError, TimeoutError, ValueError, zipfile.BadZipFile):
            pass
    raise RuntimeError("Public files unavailable or out of sync")


def kaggle(ref, path, data):
    from kaggle import api
    from requests.exceptions import HTTPError as KaggleError

    try:
        status = api.dataset_status(ref)
    except KaggleError as error:
        if error.response is None or error.response.status_code != 404:
            raise
        result = api.dataset_create_new(str(path), public=True, quiet=True, convert_to_csv=False)
    else:
        if status.lower() not in ("ready", "complete", "completed"):
            raise RuntimeError("Existing dataset is not ready")
        listed = api.dataset_list_files(ref)
        if listed.error_message or listed.next_page_token or {f.name for f in listed.files} != set(FILES):
            raise ValueError("Existing dataset has other files")
        remote = {name: download("kaggle", ref, name) for name in FILES}
        if remote == data:
            print("Kaggle data unchanged.")
            return
        digest = hashlib.sha256(data["panel.csv"]).hexdigest()[:12]
        result = api.dataset_create_version(str(path), f"Refresh annual diluted EPS panel {digest}",
                                            quiet=True, convert_to_csv=False)
    if result.status.lower() != "ok":
        raise RuntimeError("Kaggle did not accept the version")


def huggingface(ref, path):
    from huggingface_hub import HfApi

    api = HfApi(token=os.environ["HF_TOKEN"])
    if api.whoami()["name"] != ref.split("/")[0]:
        raise ValueError("Unexpected Hugging Face account")
    if not api.repo_exists(ref, repo_type="dataset"):
        api.create_repo(repo_id=ref, repo_type="dataset", private=False)
    info = api.dataset_info(ref)
    existing = {f.rfilename for f in info.siblings}
    if info.private or existing.difference({*FILES, ".gitattributes", "README.md"}):
        raise ValueError("Unexpected target repository")
    if "README.md" in existing:
        if not all(name in existing for name in FILES):
            raise ValueError("Missing files on existing repository")
        if all(download("huggingface", ref, name) == (path / name).read_bytes() for name in FILES):
            with urlopen(f"https://huggingface.co/datasets/{ref}/resolve/main/README.md", timeout=15) as r:
                if r.read(100_000) == (path / "README.md").read_bytes():
                    print("Hugging Face data and card unchanged.")
                    return
    api.upload_folder(repo_id=ref, repo_type="dataset", folder_path=str(path),
                      allow_patterns=[*FILES, "README.md"], parent_commit=info.sha,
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
            else:
                huggingface(ref, path)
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
