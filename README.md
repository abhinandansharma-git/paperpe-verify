# PaperPe Verify · SEC filing data for backtesting

**[Explore the filings](https://abhinandansharma-git.github.io/paperpe-verify/)** · [Full CSV](https://abhinandansharma-git.github.io/paperpe-verify/panel.csv) · [JSON](https://abhinandansharma-git.github.io/paperpe-verify/panel.json) · [Differences CSV](research/comparisons.csv) · [Audit checklist](CHECKLIST.md)

Apple’s fiscal 2018 diluted EPS appears as **$11.91** in one filing and **$2.98** in a later one. Its four-for-one split explains the scale of the difference. Which share basis does your backtest use?

Browse the data on [Hugging Face](https://huggingface.co/datasets/Paperpe/paperpe-verify-annual-eps) or [Kaggle](https://www.kaggle.com/datasets/paperpe/paperpe-verify-annual-eps). See [publishing notes](PUBLISHING.md) for the refresh process.

**100 SEC filers across 11 sectors** · [Companies and CIKs](companies.csv) · [Latest sector breakdown](research/README.md)

![Annual diluted EPS by sector, with comparable periods split into different and matching values](research/chart.svg)

Bars count comparable fiscal periods per sector. A single company may contribute multiple years. The original ten companies remain in the sample. We expanded coverage using the [SEC ticker directory](https://www.sec.gov/files/company_tickers.json) and selected companies with overlapping annual EPS disclosures. These are broad PaperPe groupings, not a benchmark index. Current tickers and surviving filers can introduce selection and survivorship bias. The [weekly archive](research/weekly/) preserves the earlier scope.

Join the company directory to the panel using the ten-digit `cik` as text. The two original data tables retain the same twelve columns.

## Check your backtest

[Browse 100 company histories on PaperPe](https://paperpe.in/verify/research) or compare the filing pairs for [Apple](https://paperpe.in/verify/aapl), [Microsoft](https://paperpe.in/verify/msft) and [NVIDIA](https://paperpe.in/verify/nvda).

[Open the Python notebook](backtest-eps.ipynb) to reproduce the filing cutoff and split-adjusted earnings yield example. Run it alongside `panel.csv` or from the repository root. Only the Python standard library is required.

1. Pick one historical EPS input. Match the ten-digit CIK and exact fiscal dates in the [Hugging Face panel](https://huggingface.co/datasets/Paperpe/paperpe-verify-annual-eps) or follow the [Kaggle Python example](https://www.kaggle.com/datasets/paperpe/paperpe-verify-annual-eps).
2. Compare the two linked filings against your strategy’s decision date. For Apple’s 2018 fiscal year the later filing is dated 30 October 2020. A 2019 backtest needs an independently supported source available at the time.
3. Check that the price and EPS use the same split basis. If a difference remains, record it as unresolved until you can verify the first release. [See the audit checklist](CHECKLIST.md).

<!-- survey -->
**Would your business pay US$19 once to check a fundamentals CSV covering up to 100 US companies?**

The proposed local report would flag timing differences, revisions and unmatched rows with SEC filing links. If you decide what your team buys, use your work Google account. Google verifies your email and limits responses to one per account. Keep your CSV and confidential information private.

[See the example and answer yes or no privately](https://paperpe.in/verify?utm_source=github&utm_campaign=verify19#study) · Open through 29 January 2027, 16:15 UTC.

This is a 30-day demand study by [PaperPe](https://paperpe.in). The report has not been built. There is no payment, binding order, subscription or sales call.
<!-- end survey -->

## A quick check for look-ahead bias

Suppose a company ends its quarter on 31 March, files its 10-Q on 7 May and revises revenue in August. Which number did your strategy use on 15 April?

| What you find | What to check |
| --- | --- |
| March revenue enters the model on 1 April | Was it already public in an earnings release? The quarter end alone cannot tell you. |
| A June backtest uses the August figure | Compare the original filing with later versions. |
| EPS differs by a factor of ten | Check share splits, units and adjustment conventions before treating it as an error. |

This example is hypothetical. A difference alone does not establish a vendor mistake.

## The proposed report

Your authorised CSV would stay on your computer. The report would compare supported US financial facts with SEC 10-K and 10-Q filings, link to the evidence, and separate timing flags, later revisions and unmatched rows. One report, up to 100 companies, US$19. No custom research.

You can already investigate individual cases using [SEC EDGAR](https://www.sec.gov/edgar/search/) and the [SEC financial data APIs](https://www.sec.gov/search-filings/edgar-application-programming-interfaces). We want to know whether a single report across your portfolio would save enough work to buy.

<!-- survey -->
**[See the example and business survey](https://paperpe.in/verify?utm_source=github&utm_campaign=verify19#study)**

Use a work Google account matching your business domain. Google verifies your email and limits submissions to one per account. PaperPe uses responses only to assess demand and remove duplicates. Please keep files, account details and confidential information out of the form and public issues. For removal, contact founder@paperpe.in.

<!-- end survey -->

## Use the data

Each row identifies the issuer, CIK, fiscal start and end dates, then the earliest and latest eligible filing dates, diluted EPS in USD per share, accession numbers and SEC links. Keep CIKs and accession numbers as text. Dates use YYYY-MM-DD. The downloaded JSON uses strings to preserve precision.

```python
import json
from decimal import Decimal
from urllib.request import urlopen

with urlopen("https://abhinandansharma-git.github.io/paperpe-verify/panel.json", timeout=15) as response:
    panel = json.load(response)
for row in panel:
    if Decimal(row["earlier_usd_per_share"]) != Decimal(row["later_usd_per_share"]):
        print(row["issuer_label"], row["end"], row["earlier_link"], row["later_link"])
```

Run `python3 -B -m unittest` and `python3 -B publish.py` to rebuild the site from committed data. The Monday workflow refreshes the panel first with `research.py` and publishes only after validation. [Check the latest run](https://github.com/abhinandansharma-git/paperpe-verify/actions/workflows/weekly.yml).

## Worked examples on PaperPe

- [Check what was available at decision time](https://paperpe.in/blog/detect-look-ahead-bias)
- [Reconstruct a two-stock ranking](https://paperpe.in/blog/why-stock-backtests-go-wrong)
- [Compare a provider export with Apple's filings](https://paperpe.in/blog/sec-edgar-vs-data-providers)
- [Trace two versions of Microsoft's diluted EPS](https://paperpe.in/blog/point-in-time-vs-restated-financials)
- [Triage a historical fundamentals CSV](https://paperpe.in/blog/validate-stock-fundamentals-csv)
