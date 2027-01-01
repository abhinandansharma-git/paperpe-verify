# Publishing the annual EPS panel

The weekly workflow builds GitHub Pages and validates two public datasets. Both use the slug `paperpe-verify-annual-eps`. Reserve it for this project only. The public owner handle will be visible. Never commit credentials, form responses or contact lists.

| Destination | Actions variable (public handle) | Actions secret (publisher token) |
| --- | --- | --- |
| [Kaggle](https://www.kaggle.com/settings) | KAGGLE_USERNAME | KAGGLE_API_TOKEN |
| [Hugging Face](https://huggingface.co/settings/tokens) | HF_USERNAME | HF_TOKEN |

Set each pair in repository Settings → Secrets and variables → Actions. Use dedicated tokens with only the permissions needed to create and update the public dataset. Use a Kaggle API token, not a legacy key. For Hugging Face use the individual token owner's username. Each platform can be enabled independently.

Run the weekly workflow from Actions on main or wait for Monday's refresh. A missing pair yields a warning and skips that upload. Check each job summary for public verification before sharing links. Hugging Face updates only the existing Paperpe dataset. The publisher checks the public Git file identifiers for the generated card and both CSVs without downloading them. The card refreshes counts when the panel changes. Unchanged packages are skipped. Kaggle keeps its original card and CSV checks.

Both platform descriptions link to the public backtest walkthrough. The optional business survey lives on GitHub and follows the existing study deadline. Treat GitHub referrers as partial traffic signals. Never attribute individual form responses to a dataset or interpret downloads as distinct people.

Kaggle's public listing and metadata endpoints can refresh at different times. Check the public description and all three tags before any edit. Check the extended source, frequency and column fields separately. If these are stale, warn without republishing an already matching card.

The Hub uses JSON Lines representations of the same two tables to keep ten-digit CIK strings intact. Both original CSVs remain available. Run the row-equivalence tests before publishing.

Kaggle publication is restricted to public dataset 15064684. The publisher checks the two CSVs, updates a data version only for changed files and synchronizes the educational description, field documentation, tags, provenance and weekly cadence independently. Preserve existing access and license. Check public metadata before retrying a failed update. The publisher never starts notebook compute. The example runs locally with Python’s standard library. Checks use version notes and file sizes on Kaggle and blob IDs on Hugging Face. They never fetch remote dataset files. Kaggle verification cannot independently establish remote byte equality. Historical counts include possible automation. Monitor public metadata and GitHub referral aggregates separately from the original purchase-intent study.

Local checks from the repository root

```sh
python -B publish.py
python -B mirrors.py check
python -B -m unittest
```
