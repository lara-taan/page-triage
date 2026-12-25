<p align="center">
  <img src="docs/images/readme-banner.png" alt="PageTriage: prioritize the pages that are losing organic search traffic">
</p>

<p align="center">
  <a href="https://lara-taan.github.io/page-triage/"><b>Live demo</b></a>
  &nbsp;&nbsp;|&nbsp;&nbsp;
  <a href="https://lara-taan.github.io/page-triage/paper/"><b>Research paper</b></a>
  &nbsp;&nbsp;|&nbsp;&nbsp;
  <a href="#installation"><b>Installation</b></a>
</p>

<p align="center">
  <a href="https://github.com/lara-taan/page-triage/actions/workflows/tests.yml"><img src="https://github.com/lara-taan/page-triage/actions/workflows/tests.yml/badge.svg" alt="Test status"></a>
  <img src="docs/images/badges/python.svg" alt="Python 3.11 or newer">
  <a href="LICENSE"><img src="docs/images/badges/license.svg" alt="MIT license"></a>
</p>

Pages that once ranked well in Google lose their clicks quietly, and content teams can review only a fraction of them. **PageTriage decides which declining pages deserve attention first.** It turns daily Search Console data into a ranked review list, with the estimated click loss, the pattern of decline and a first check for every page.

The ranking comes from an experiment on real search data: a random forest, a transparent rule and simple baselines, compared month by month on clients the model had never seen. The model showed no reliable advantage at the top of the list, so the rule is what ships.

<table>
  <tr>
    <th width="25%">78.8M</th>
    <th width="25%">427K+</th>
    <th width="25%">70</th>
    <th width="25%">98%</th>
  </tr>
  <tr>
    <td align="center" valign="top"><b>search records</b><br>in the research dataset, 73.4M of them read by the backtests</td>
    <td align="center" valign="top"><b>pages</b><br>in the dataset, giving 78,316 eligible page-months</td>
    <td align="center" valign="top"><b>clients</b><br>pseudonymized, 19 to 37 of them in each monthly test</td>
    <td align="center" valign="top"><b>precision@50</b><br>in the final test, against a 65% base rate. Six-month range: 80–98%</td>
  </tr>
</table>

## The application

<p align="center">
  <a href="https://lara-taan.github.io/page-triage/"><img src="docs/images/demo.gif" width="900" alt="Screen recording of the web app: selecting pages in the ranked list shows their daily clicks, category and first check, then the list is filtered by website"></a>
</p>

Set a review budget, filter by website, inspect a page's daily clicks and export the list. The [demo](https://lara-taan.github.io/page-triage/) opens with fictional websites and also accepts your own CSV, which is processed in the browser and never uploaded.

## Architecture

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/architecture-dark.png">
  <img src="docs/images/architecture-light.png" alt="Architecture diagram with two parts. The ML experimentation pipeline runs offline: research dataset, feature engineering, temporal backtest, results. The deployed scoring engine has no trained model: a Search Console CSV becomes a page-month table, then the heuristic rule ranks it, in Python for the command line and in JavaScript for the web app.">
</picture>

The random forest exists only in the offline pipeline. The deployed engine applies one rule:

> A page is **fading** when 35% or less of its monthly clicks fall in the last 15 days. Fading pages are ranked by **missing clicks**: what a steady page would have received in those days, minus what the page received.

It then assigns the first matching category, so that quick technical checks come before any rewriting:

| Pattern of decline | First check |
|---|---|
| At least 40% of the site's pages are fading | One shared cause across the site |
| Impressions down 90% or more | Page availability and indexing |
| One day holds at least 25% of the clicks | None yet, wait another month |
| Impressions down, position 2 or more places lower | Pages now ranking above |
| Impressions down, position similar | Search demand for the topic |
| Impressions similar, clicks down | Title and snippet |

## Machine learning experiment

**Question.** Can a trained model select declining pages more reliably than a transparent rule? The target is whether a page's clicks per day are still more than 20% down in the following month, and precision@50 is the share of the top 50 pages where that holds.

**Data engineering.** DuckDB aggregates daily Parquet records into one row per page and month. Pages with incomplete months, duplicated records or fewer than 10 clicks are removed.

**Features and model.** Twelve features describe page scale, search performance, trend within the month, click stability, history and age. They feed a random forest of 300 trees, compared with the rule, two single-signal baselines and the base rate.

**Validation.** Each control removes one source of optimistic bias:

- **Temporal backtesting:** the model trains only on months before the one it ranks.
- **Unseen-client validation:** no client appears in both training and scoring data.
- **Leakage experiment:** the following month's clicks are planted as a feature, to confirm that the evaluation exposes a leak.
- **Pre-specified final test:** success criteria were [committed](https://github.com/lara-taan/flyrank-ml-internship/commit/94ba06faf09da20bd99b12468bbcf6dec9ca75cc) before the last month's outcomes were opened.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/validation-dark.png">
  <img src="docs/images/validation-light.png" width="820" alt="Bar chart of random forest AUC. March list: 0.62 with the temporal and unseen-client split, 0.71 with a random split, 0.98 with a planted leak. April list: 0.60, 0.67 and 0.98.">
</picture>

A random split inflates the model's AUC in both months. On the March list it would even have reversed the conclusion: precision@50 was 88% with a random split and 76% under strict validation, against 82% for the rule.

## Findings

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/results-dark.png">
  <img src="docs/images/results-light.png" width="820" alt="Line chart of precision at 50 for lists made from December 2025 to May 2026. The rule stays between 80% and 98%, the random forest between 72% and 98%, and a random pick between 29% and 65%.">
</picture>

The rule stayed at or above 80% in all six months, at least 29 points above a random pick. The random forest was ahead in two months, behind in two, and tied in the final test.

### Why the heuristic was selected

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/selection-dark.png">
  <img src="docs/images/selection-light.png" width="820" alt="Final test, heuristic rule against random forest. Precision at 50: 98% and 98%. Share of the top 50 from one client: 20% and 98%. Missing clicks covered by the top 50: 3,008 and 370.">
</picture>

The model orders the *complete* list better, with a higher AUC in all five months it was tested (0.65 against 0.57 in the final one). Reviewers only work through the top, where it showed no reliable advantage: the 95% bootstrap interval for the final difference runs from −8 to +6 points. The rule also covers more clients and larger losses, needs no training, and can explain every pick.

<details>
<summary><b>All ranking methods</b></summary>

<br>

| Method | Precision@50, six months | Final test | Final AUC |
|---|---:|---:|---:|
| **Heuristic rule** | **80–98%** | 98% | 0.57 |
| Random forest (five months) | 72–98% | 98% | 0.65 |
| Lowest late-click share | 64–98% | 98% | 0.65 |
| Most clicks | 36–76% | 76% | 0.54 |
| Random pick (base rate) | 29–65% | 65% | 0.50 |

Full output: [`results/backtest.json`](results/backtest.json)

</details>

## Engineering

- **Python package and CLI.** [`src/pagetriage`](src/pagetriage) separates data sources, aggregation, scoring and evaluation. The backtest and the CLI share the same query and rule, so the evaluated logic is the deployed logic.
- **Browser-side engine.** The [web app](docs) is static JavaScript with no server. Python and JavaScript must produce identical lists, or the build fails.
- **Automated tests.** [25 tests](tests) cover hand-calculated scores, time and client separation, the planted leak and cross-language parity. GitHub Actions runs them on Python 3.11 and 3.13.
- **Reproducible results.** One command repeats the backtest with fixed seeds, and a [notebook](notebooks/walkthrough.ipynb) walks through the method without needing data access.

## Installation

Requires Python 3.11 or newer.

```bash
git clone https://github.com/lara-taan/page-triage
cd page-triage
pip install -e .

pagetriage sample --out sample.csv      # generate fictional data
pagetriage rank sample.csv --top 10     # print the review list
```

For your own site, provide one row per page and day, covering at least one full month. The Search Console API and BigQuery export can produce this, but the standard export can't.

```csv
page,date,clicks,impressions,position
https://example.com/soup,2026-05-01,14,320,4.2
```

<details>
<summary><b>Run the tests</b></summary>

<br>

```bash
pip install -e ".[dev]"
pytest
```

The tests use generated data only. The parity tests need Node.js.

</details>

<details>
<summary><b>Reproduce the backtest</b></summary>

<br>

[Request access](https://huggingface.co/datasets/FlyRank/internship-warehouse) to the dataset and create a Hugging Face read token first.

```bash
pip install -e ".[research]"
export HF_TOKEN=your_read_token
pagetriage backtest --out my-results
```

</details>

## Limitations

- **Decision support, not forecasting.** PageTriage ranks pages that have already declined. For predicting a further decline, the rule is close to random (AUC 0.49 to 0.52).
- **No causal claims.** It doesn't explain why a page declined, and the effect of refreshing a page was never tested.
- **One held-out month for the rule.** The 35% threshold was chosen on the March and April lists. In the final month 65% of all pages declined, which makes 98% easier to reach.
- **Limited coverage.** Six months can't separate seasonality from lasting decline, and the three largest clients hold 54% to 75% of the eligible pages.

## Data and license

The research uses the pseudonymized [FlyRank ML Internship dataset](https://huggingface.co/datasets/FlyRank/internship-warehouse), provided by [FlyRank](https://flyrank.ai). Its terms prohibit redistribution, so this repository contains only code and aggregate results. No client, page or query is identified.

Code is available under the [MIT License](LICENSE), and the fonts ([IBM Plex](docs/fonts/LICENSE-IBM-Plex.txt) and [STIX Two](docs/fonts/LICENSE-STIX-Two.txt)) under the SIL Open Font License.
