# PaperPe Verify · Can your backtest see the future?

**Free SEC research** · [Ten filing comparisons](research/README.md) · [Download the CSV](research/comparisons.csv) · [Audit checklist and methodology](CHECKLIST.md)

The [weekly study](https://github.com/abhinandansharma-git/paperpe-verify/actions/workflows/weekly.yml) compares reported annual diluted earnings per share across ten selected US issuers. Each observation links to two SEC filings. Start with the evidence, then decide whether the same check across your own data would be useful.

**Would your business pay US$19 once to check a fundamentals CSV covering up to 100 US companies?**

[Record your team's purchase intent in Google Forms](https://docs.google.com/forms/d/e/1FAIpQLSfq7lDTGLpGJshka3EWojkwxSA3YSnTsyl6OCPUSrVPehCdJA/viewform) · Open through 29 January 2027, 16:15 UTC.

This is a 30-day demand study by [PaperPe](https://paperpe.in). The report has not been built. There is no payment, binding order, subscription or sales call.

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

**[Would you buy this report? Answer yes or no privately](https://docs.google.com/forms/d/e/1FAIpQLSfq7lDTGLpGJshka3EWojkwxSA3YSnTsyl6OCPUSrVPehCdJA/viewform)**

Use a work Google account matching your business domain. Google verifies your email and limits submissions to one per account. PaperPe uses responses only to assess demand and remove duplicates. Please keep files, account details and confidential information out of the form and public issues. For removal, contact founder@paperpe.in.

## Worked examples on PaperPe

- [Check what was available at decision time](https://paperpe.in/blog/detect-look-ahead-bias)
- [Reconstruct a two-stock ranking](https://paperpe.in/blog/why-stock-backtests-go-wrong)
- [Compare a provider export with Apple's filings](https://paperpe.in/blog/sec-edgar-vs-data-providers)
- [Trace two versions of Microsoft's diluted EPS](https://paperpe.in/blog/point-in-time-vs-restated-financials)
- [Triage a historical fundamentals CSV](https://paperpe.in/blog/validate-stock-fundamentals-csv)
