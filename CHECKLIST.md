# A filing check you can repeat

Pick a decision timestamp and a single metric before you inspect the outcome. Keep customer data and licensed exports private.

- [ ] Record the issuer CIK, form, accession and the filing's acceptance time. Preserve leading zeros in identifiers.
- [ ] Compare the exact period start and end, unit, taxonomy tag and entity scope. Separate quarterly from cumulative values.
- [ ] Find the first document that actually disclosed the value. An earlier earnings release can precede a 10-Q.
- [ ] Compare public availability and actual ingestion with your strategy's decision cutoff. A filing day alone cannot resolve intraday timing.
- [ ] Preserve all versions. Check split factors, discontinued operations and changes in accounting policy before assigning a cause.
- [ ] Record agreements, differences and unresolved rows separately. Re-run the selection with unresolved inputs omitted.

## Reproduce the public study

Open the [ten examples](research/README.md) or [CSV](research/comparisons.csv). Each row links to both SEC filing indexes. Select the 10-K document on each index, locate the income statement and match the period headings. Example: Apple reported diluted EPS of $11.91 for fiscal 2018. The [2020 filing](https://www.sec.gov/Archives/edgar/data/320193/000032019320000096/aapl-20200926.htm) describes a four-for-one split. Dividing by four gives $2.9775, consistent with $2.98 at cent precision.

The [script](research.py) uses SEC [Companyfacts](https://www.sec.gov/search-filings/edgar-application-programming-interfaces) for AAPL, MSFT, NVDA, AMZN, GOOGL, TSLA, NFLX, WMT, AVGO and CMG. Labels identify a fixed, deliberately selected panel. Matching uses CIK, US GAAP EarningsPerShareDiluted, USD/shares and exact start and end. We include 10-K and 10-K/A periods ending from 2014 onward with 350–380 elapsed days.

Within an issuer-period, identical repeated facts within an accession collapse. Conflicting values within one accession or distinct accessions filed on the same day exclude the period. We compare the earliest and latest eligible filing dates for periods with at least two observations. The denominator counts those periods. The CSV contains only unequal endpoints, including differences caused by rounding. Intermediate changes that reverse will be missed. These results do not establish trading losses, look-ahead bias or a formal restatement.

Run `python3 -B -m unittest` and then `python3 -B research.py` with Python 3.11+ using the standard library. If you fork the study, replace the contact in the User-Agent with your own before making requests. Follow [SEC fair access](https://www.sec.gov/search-filings/edgar-search-assistance/accessing-edgar-data). No API key, market feed or private data is needed. The job stops on blocking responses or missing coverage. Published files remain at the last successful run.

[Return to the nonbinding US$19 study](README.md)
