# Publishing the annual EPS panel

The weekly workflow builds GitHub Pages and validates two public datasets. Both use the slug `paperpe-verify-annual-eps`. Reserve it for this project only. The public owner handle will be visible. Never commit credentials, form responses or contact lists.

| Destination | Actions variable (public handle) | Actions secret (publisher token) |
| --- | --- | --- |
| [Kaggle](https://www.kaggle.com/settings) | KAGGLE_USERNAME | KAGGLE_API_TOKEN |
| [Hugging Face](https://huggingface.co/settings/tokens) | HF_USERNAME | HF_TOKEN |

Set each pair in repository Settings → Secrets and variables → Actions. Use dedicated tokens with only the permissions needed to create and update the public dataset. Use a Kaggle API token, not a legacy key. For Hugging Face use the individual token owner's username. Each platform can be enabled independently.

Run the weekly workflow from Actions on main or wait for Monday's refresh. A missing pair yields a warning and skips that upload. Check each job summary for public verification before sharing links. The publisher checks both CSVs anonymously against the validated snapshot and skips unchanged data. If indexing is slow, check the public files before rerunning.

Only public EPS observations, source links and documentation belong in the datasets. No outreach, hosted inference, paid compute or payment collection. Downloads are separate from the $19 purchase-intent study.

Local checks from the repository root

```sh
python -B publish.py
python -B mirrors.py check
python -B -m unittest
```
