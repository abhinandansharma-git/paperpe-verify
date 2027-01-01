"""Public SEC Companyfacts research. No customer inputs or third-party packages."""
import csv
import json
import re
import time
from datetime import datetime, timezone, date
from decimal import Decimal
from pathlib import Path
from urllib.request import Request, urlopen

def roster(path):
    with path.open(encoding="utf-8", newline="") as stream:
        companies = list(csv.DictReader(stream))
    if (len(companies) != 100 or len({r["ticker"] for r in companies}) != 100
            or len({r["cik"] for r in companies}) != 100
            or len({r["sector"] for r in companies}) != 11):
        raise ValueError("Expected 100 unique companies across 11 sectors")
    for r in companies:
        if (not re.fullmatch("[A-Z]{1,5}", r["ticker"]) or not re.fullmatch("[0-9]{10}", r["cik"])
                or not re.fullmatch("[A-Za-z ]+", r["sector"]) or not r["company"].strip()):
            raise ValueError("Invalid company record")
    return companies


COMPANIES = roster(Path(__file__).with_name("companies.csv"))
PANEL = {r["ticker"]: int(r["cik"]) for r in COMPANIES}
SECTOR = {r["ticker"]: r["sector"] for r in COMPANIES}
NAMES = {r["ticker"]: r["company"] for r in COMPANIES}
SECTORS = sorted(set(SECTOR.values()))


def coverage():
    return "\n".join(f"| {s} | {', '.join(t for t in PANEL if SECTOR[t]==s)} |" for s in SECTORS)
HEADER = "issuer_label cik start end earlier_filed earlier_usd_per_share earlier_accession earlier_link later_filed later_usd_per_share later_accession later_link".split()


def observations(facts, cik):
    if int(facts["cik"]) != cik:
        raise ValueError("Unexpected issuer")
    records = facts["facts"]["us-gaap"]["EarningsPerShareDiluted"]["units"]["USD/shares"]
    groups = {}
    for r in records:
        if r["form"] not in ("10-K", "10-K/A") or not r.get("start"):
            continue
        start, end, filed = (date.fromisoformat(r[k]) for k in ("start", "end", "filed"))
        if end.year < 2014 or not 350 <= (end-start).days <= 380 or filed < end:
            continue
        accession = r["accn"]
        if not re.fullmatch(r"[0-9]{10}-[0-9]{2}-[0-9]{6}", accession):
            raise ValueError("Unexpected accession")
        value = Decimal(str(r["val"]))
        if not value.is_finite():
            raise ValueError("Unexpected EPS")
        key = (start.isoformat(), end.isoformat())
        groups.setdefault(key, {}).setdefault((filed.isoformat(), accession), set()).add(value)
    if not groups:
        raise ValueError("No eligible periods")
    return groups


def compare(label, cik, periods, include_equal=False):
    rows, eligible, ambiguous = [], 0, 0
    for (start, end), versions in sorted(periods.items()):
        if any(len(v) != 1 for v in versions.values()) or len({k[0] for k in versions}) < len(versions):
            ambiguous += 1
            continue
        if len(versions) < 2:
            continue
        eligible += 1
        def entry(k):
            filed, acc = k
            url = f"https://www.sec.gov/Archives/edgar/data/{cik}/{acc.replace('-', '')}/{acc}-index.html"
            return [filed, format(next(iter(versions[k])), "f"), acc, url]
        early, late = min(versions), max(versions)
        if include_equal or versions[early] != versions[late]:
            rows.append([label, f"{cik:010d}", start, end, *entry(early), *entry(late)])
    return rows, eligible, ambiguous


def fetch(cik):
    req = Request(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010d}.json",
                  headers={"User-Agent": "PaperPe Research founder@paperpe.in"})
    for attempt in range(3):
        time.sleep(1 + attempt * 4)
        try:
            with urlopen(req, timeout=45) as res:
                return json.load(res, parse_float=Decimal)
        except OSError as error:
            if getattr(error, "code", None) in (403, 429) or attempt == 2:
                raise


def main(source=fetch):
    panel, eligible, ambiguous = [], 0, 0
    for label, cik in PANEL.items():
        found, count, skipped = compare(label, cik, observations(source(cik), cik), include_equal=True)
        if not count:
            raise ValueError(f"No comparable periods for {label}")
        panel.extend(found)
        eligible += count
        ambiguous += skipped
    rows = [r for r in panel if Decimal(r[5]) != Decimal(r[9])]
    if len(panel) != eligible or not rows:
        raise ValueError("Unexpected coverage. Keep last published report.")
    day = datetime.now(timezone.utc).date()
    out = Path("research")
    out.mkdir(exist_ok=True)
    # Keep the previous publication date when no underlying evidence changed.
    if (out/'snapshot.json').exists() and (out/'panel.csv').exists():
        prior = json.loads((out/'snapshot.json').read_text())
        with (out/'panel.csv').open(encoding='utf-8', newline='') as f:
            if prior.get('excluded') == ambiguous and list(csv.reader(f)) == [list(HEADER)] + [list(map(str,r)) for r in panel]:
                print('Unchanged annual filings. Retaining previous archive.')
                return
    with (out / "panel.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(HEADER)
        writer.writerows(panel)
    (out / "snapshot.json").write_text(json.dumps(dict(as_of=str(day), excluded=ambiguous)) + "\n", encoding="utf-8")
    with (out / "comparisons.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(HEADER)
        writer.writerows(rows)
    lines = [f"# Annual diluted EPS watch · {day} UTC", "",
             f"Across {len(PANEL)} selected issuers, **{len(rows)} of {eligible}** comparable annual periods had different earliest and latest reported values. We excluded {ambiguous} ambiguous periods.",
             "", "These are differences between filings. A stock split, for example, can change comparative EPS without any accounting error. The panel deliberately includes split histories. Do not extrapolate to the market.",
             "", "[Download all differences](comparisons.csv) · [Method and checklist](../CHECKLIST.md) · [Study details](../README.md)", "",
             "## Coverage by sector", "",
             "These are broad PaperPe groupings. The [company directory](../companies.csv) maps SEC identifiers to sectors. This is a selected panel, not an index or a historical membership list.", "",
             "Sector | Companies", "---|---", coverage(), "",
             "[Complete panel](panel.csv) · [Weekly archive](weekly/) · [Explore the data](https://abhinandansharma-git.github.io/paperpe-verify/)", "",
             "## Selected examples with filing indexes", "",
             "Issuer | Period end | Earlier USD/share | Later USD/share | Earlier filing | Later filing",
             "---|---|---:|---:|---|---"]
    selected = sorted(rows, key=lambda r: (r[3], r[0]), reverse=True)[:10]
    for r in selected:
        lines.append(f"{r[0]} | {r[3]} | {r[5]} | {r[9]} | [{r[4]}]({r[7]}) | [{r[8]}]({r[11]})")
    (out / "README.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(lines[2])


if __name__ == "__main__":
    main()
