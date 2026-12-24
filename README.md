<p align="center">
  <img src="docs/images/readme-banner.png" alt="PageTriage: prioritize the pages that are losing organic search traffic">
</p>

<p align="center">
  <a href="https://lara-taan.github.io/pagetriage/"><b>Live demo</b></a>
  &nbsp;&nbsp;|&nbsp;&nbsp;
  <a href="https://lara-taan.github.io/pagetriage/paper/"><b>Research paper</b></a>
  &nbsp;&nbsp;|&nbsp;&nbsp;
  <a href="notebooks/walkthrough.ipynb"><b>Notebook walkthrough</b></a>
</p>

<p align="center">
  <a href="https://github.com/lara-taan/pagetriage/actions/workflows/tests.yml"><img src="https://github.com/lara-taan/pagetriage/actions/workflows/tests.yml/badge.svg" alt="Test status"></a>
  <img src="docs/images/badges/python.svg" alt="Python 3.11 or newer">
  <img src="docs/images/badges/duckdb.svg" alt="DuckDB">
  <img src="docs/images/badges/scikit-learn.svg" alt="scikit-learn">
  <a href="LICENSE"><img src="docs/images/badges/license.svg" alt="MIT license"></a>
</p>

PageTriage analyzes daily Google Search Console data, detects pages whose clicks have dropped, and ranks them for human review. Each page comes with an estimate of its lost clicks, a reason code and a recommended first check.

The scoring rule was benchmarked against a random forest and simple baselines. It was kept because the model, tested on later months and unseen clients, showed no reliable gain at the top of the list.

<table align="center">
  <tr>
    <th>73.4M</th>
    <th>78,316</th>
    <th>6</th>
    <th>80–98%</th>
  </tr>
  <tr>
    <td align="center">daily search records<br>processed</td>
    <td align="center">page-month examples<br>evaluated</td>
    <td align="center">monthly<br>backtests</td>
    <td align="center">precision@50 of the rule<br>(random pick: 29–65%)</td>
  </tr>
</table>

> [!NOTE]
> PageTriage is a decision-support tool, not a forecasting system. It ranks pages that have **already declined**. The random forest is an offline experiment and isn't used by the app or the command line.

## Demo

<p align="center">
  <a href="https://lara-taan.github.io/pagetriage/"><img src="docs/images/demo.gif" width="900" alt="Screen recording of the web app: selecting pages in the ranked list shows their daily clicks, reason and first step, then the list is filtered by website"></a>
</p>

The demo opens with fictional websites. You can also load your own CSV, which is processed in the browser and never uploaded.

## System architecture

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/architecture-dark.png">
  <img src="docs/images/architecture-light.png" alt="Architecture diagram. ML experimentation: the research dataset becomes a feature table in DuckDB, then a temporal backtest of a random forest and baselines, then results. Heuristic scoring engine: a Search Console CSV becomes a page-month table, then the rule and reason codes, then a review list, in Python for the command line and in JavaScript for the web app.">
</picture>

- **Shared code path.** The backtest and the command line use the same aggregation query and the same rule, so the evaluated logic is the shipped logic.
- **Serverless front end.** The web app is static JavaScript on GitHub Pages.
- **Parity testing.** CI runs the Python and JavaScript engines on the same generated data and fails if their output differs.

## Scoring engine

A page is **fading** when 35% or less of its monthly clicks fall in the last 15 days. Fading pages are ranked by **missing clicks**, the gap between a steady page and the observed one:

```text
missing_clicks = monthly_clicks × 15 / days_in_month − clicks_in_last_15_days
```

A page with 310 clicks in May would have 150 of them in the last 15 days if it were steady. With only 50, it is missing 100.

Each page then receives the first category that matches, ordered so that inexpensive checks come before content work:

| Category | Signal | First check |
|---|---|---|
| Whole site fading | At least 40% of the site's pages are fading | Look for one shared cause |
| Nearly gone | Impressions down 90% or more | Page availability and indexing |
| One-day spike | One day holds at least 25% of the clicks | Wait for another month of data |
| Losing its place | Impressions down, position 2 or more places lower | Compare with the pages now ranking above |
| Shown less | Impressions down, position similar | Search demand for the topic |
| Shown but not clicked | Impressions similar, clicks down | Title and snippet |

## Machine learning methodology

The experiment asked whether a trained model selects pages more reliably than a transparent rule.

**Target.** Binary: are the page's clicks per day in the following month more than 20% below the listed month?

**Feature engineering.** Twelve features per page and month, computed in DuckDB and pandas:

| Group | Features |
|---|---|
| Scale | Log clicks, log impressions |
| Search performance | Click-through rate, average position |
| Trend within the month | Late click ratio, late impression ratio, last-week ratio, position change |
| Stability | Best-day share, share of days with clicks |
| History | Clicks compared with the previous month, page age |

**Model.** Random forest with 300 trees, at least 20 samples per leaf and median imputation. It is compared with the rule, two single-signal baselines and the base rate.

**Validation**

| Technique | Implementation |
|---|---|
| Temporal backtesting | Each list is scored by a model trained only on earlier months |
| Unseen-client validation | Five client groups. A client's pages are never in the training data of the model that scores them |
| Data leakage experiment | The following month's clicks are planted as a feature, to confirm that the evaluation exposes leakage |
| Uncertainty | 1,000 bootstrap samples, drawn by client |
| Pre-specified final test | Success criteria [committed](https://github.com/lara-taan/flyrank-ml-internship/commit/94ba06faf09da20bd99b12468bbcf6dec9ca75cc) before the final month's outcomes were opened |

## Experimental results

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/results-dark.png">
  <img src="docs/images/results-light.png" width="860" alt="Line chart of precision at 50 for lists made from December 2025 to May 2026. The rule stays between 80% and 98%, the random forest between 72% and 98%, and a random pick between 29% and 65%.">
</picture>

| Ranking method | Precision@50, range | Final test: precision@50 | AUC | Largest client's share of the top 50 | Missing clicks covered |
|---|---:|---:|---:|---:|---:|
| **Heuristic rule (shipped)** | **80–98%** | **98%** | 0.57 | **20%** | **3,008** |
| Random forest | 72–98% | 98% | **0.65** | 98% | 370 |
| Lowest late-click share | 64–98% | 98% | **0.65** | 98% | 362 |
| Most clicks | 36–76% | 76% | 0.54 | 28% | 836 |
| Random pick (base rate) | 29–65% | 65% | 0.50 | – | – |

<sub>The last four columns describe the final test, the May 2026 list. The random forest covers five months, because it needs an earlier month to train on.</sub>

**Why the rule shipped.** The random forest ordered the full list better (higher AUC in all five months), but it showed no reliable gain in the top 50, which is the part people review. In the final test the two tied, with a 95% interval of −8 to +6 points for the difference. The model also took 49 of its 50 pages from one client. The rule covered more clients, about eight times more missing clicks, and needs no training.

### Effect of the validation design

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/validation-dark.png">
  <img src="docs/images/validation-light.png" width="860" alt="Bar chart of random forest AUC. March list: 0.62 with the temporal and unseen-client split, 0.71 with a random split, 0.98 with a planted leak. April list: 0.60, 0.67 and 0.98.">
</picture>

A random split overstated performance in both months. On the March list it would also have reversed the conclusion: the model's precision@50 was 88% with a random split and 76% with the strict one, against 82% for the rule.

## Installation

Requires Python 3.11 or newer.

```bash
git clone https://github.com/lara-taan/pagetriage
cd pagetriage
pip install -e .

pagetriage sample --out sample.csv      # generate fictional data
pagetriage rank sample.csv --top 10     # print the ranked list
```

To analyze your own site, provide one row per page and day for at least one full month:

```csv
page,date,clicks,impressions,position
https://example.com/soup,2026-05-01,14,320,4.2
```

```bash
pagetriage rank my-data.csv --month 2026-05 --out review-list.csv
```

The standard Search Console export doesn't combine pages and dates. The API and the BigQuery export do.

## Reproducibility

**Backtest.** The dataset is free but gated: [request access](https://huggingface.co/datasets/FlyRank/internship-warehouse) and create a Hugging Face read token. All random steps use a fixed seed.

```bash
pip install -e ".[research]"
export HF_TOKEN=your_read_token
pagetriage backtest --out my-results
```

**Tests.** They run on generated data and need no access. The parity tests require Node.js.

```bash
pip install -e ".[dev]"
pytest
```

The published numbers are in [`results/backtest.json`](results/backtest.json).

## Repository structure

```text
src/pagetriage/
├── sources.py      Search Console CSV and research dataset readers
├── table.py        page-month aggregation, features and target
├── playbook.py     scoring rule, reason codes and first checks
├── backtest.py     random forest, baselines and validation experiments
├── sample.py       fictional data generator
└── cli.py          command line interface
docs/               web app and research paper
notebooks/          step-by-step walkthrough
results/            backtest output, aggregates only
tests/              rule, evaluation, parity and command line tests
```

## Limitations

- **No early warning.** For predicting a further decline, the rule is close to random (AUC 0.49 to 0.52).
- **No causal claims.** The data doesn't show why a page declined, and the effect of refreshing a page was never tested.
- **Limited held-out evidence.** The 35% threshold was chosen on the March and April lists, so only the final month was held out for the rule. In that month 65% of all pages declined, which makes 98% easier to reach.
- **Limited coverage.** Six months can't separate seasonality from lasting decline, the three largest clients hold 54% to 75% of the pages, and pages with fewer than 10 monthly clicks are excluded.

## Acknowledgments

The research uses the [FlyRank ML Internship dataset](https://huggingface.co/datasets/FlyRank/internship-warehouse), provided by [FlyRank](https://flyrank.ai) during a machine learning internship. The data is pseudonymized and can't be redistributed, so this repository contains only code and aggregate results.

Released under the [MIT License](LICENSE). IBM Plex is licensed under the [SIL Open Font License](docs/fonts/LICENSE.txt).

Developed by [Lara Taan](https://github.com/lara-taan), AI Engineering student.
