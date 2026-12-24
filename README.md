<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/images/logo-dark.png">
    <img src="docs/images/logo-light.png" width="330" alt="PageTriage">
  </picture>
</p>

<p align="center">
  Find the web pages that are losing Google clicks, and decide which ones to review first.
</p>

<p align="center">
  <a href="https://lara-taan.github.io/pagetriage/"><b>Live demo</b></a>
  &nbsp;&nbsp;|&nbsp;&nbsp;
  <a href="https://lara-taan.github.io/pagetriage/paper/"><b>Research paper</b></a>
  &nbsp;&nbsp;|&nbsp;&nbsp;
  <a href="notebooks/walkthrough.ipynb"><b>Walkthrough</b></a>
</p>

<p align="center">
  <a href="https://lara-taan.github.io/pagetriage/">
    <picture>
      <source media="(prefers-color-scheme: dark)" srcset="docs/images/app-dark.png">
      <img src="docs/images/app-light.png" width="920" alt="The PageTriage web app: a ranked list of fading pages, with one page open to show its daily clicks and first step">
    </picture>
  </a>
</p>

PageTriage turns daily Google Search Console data into a ranked review list. Each page comes with its lost clicks, the way it is fading, and the first thing to check. It runs in the browser or from the command line.

The ranking was backtested on 73.4 million daily rows of pseudonymized search data, against simple baselines and a random forest.

## Results

Each list was made with data up to the last day of a month, then checked against the following month. A page counts as *still down* when its clicks per day are more than 20% lower.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/results-dark.png">
  <img src="docs/images/results-light.png" width="840" alt="Line chart of the top 50 pages still down one month later, for lists made from December 2025 to May 2026. The rule stays between 80% and 98%, the random forest between 72% and 98%, and a random pick between 29% and 65%.">
</picture>

- **The rule held up every month.** 80% to 98% of its top 50 pages were still down, at least 29 points above a random pick.
- **The random forest did not replace it.** It was ahead in two months, behind in two, and tied at 98% in the final test (95% range for the gap: −8 to +6 points). In that test, 49 of the model's 50 pages came from a single client, against 10 for the rule.
- **The split decided the story.** On the March list, a random split put the model ahead of the rule, 88% to 82%. On later months and unseen clients, the same model scored 76%.

The model did order the *full* list better in every month it was tested (AUC 0.65 against 0.57 in the final test). PageTriage ships the rule because the model brought no reliable gain at the top of the list, where the reviews happen, and the rule can be explained in one sentence.

## How it works

**A page is fading when 35% or less of its month's clicks came in the last 15 days.** Fading pages are ranked by *missing clicks*: what a steady page would have received in those days, minus what this page did.

For example, a steady page with 310 clicks in May would get 150 of them in the last 15 days. A page that got only 50 is missing 100.

Each page then gets the first type that fits, with the cheapest checks first:

| Type | Signal | First step |
|---|---|---|
| Whole site fading | 40% or more of the site's pages are fading | Check the site once, not page by page |
| Nearly gone | Views fell by 90% or more | Check that the page opens and is still in Google |
| One-day spike | One day brought 25% or more of the clicks | Wait and look again next month |
| Losing its place | Fewer views, and 2 or more positions lower | Compare it with the pages now above it |
| Shown less | Fewer views, similar position | Check if people still search for this |
| Shown but not clicked | Similar views, fewer clicks | Look at the title and snippet |

## Architecture

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/architecture-dark.png">
  <img src="docs/images/architecture-light.png" width="920" alt="Data flow: the research dataset and a Search Console CSV both become a page-month table in DuckDB, which feeds the backtest and the Python rule. The browser runs the same rule in JavaScript.">
</picture>

- **One table for research and product.** The backtest and the command line share the same DuckDB query and the same rule, so the code that was evaluated is the code that runs.
- **No server.** The web app is static. A visitor's file is read in the browser and never uploaded.
- **Two implementations, one result.** The rule exists in Python and JavaScript. CI runs both on generated data and fails if the lists differ.

| Path | Contents |
|---|---|
| [`src/pagetriage/`](src/pagetriage) | Data sources, page-month table, rule, backtest and command line |
| [`docs/`](docs) | Web app and paper, served by GitHub Pages |
| [`results/`](results) | Backtest output, totals only |
| [`tests/`](tests) | Hand-checked rule cases, evaluation safeguards, Python and JavaScript parity |

## Evaluation

The backtest covers six lists, from December 2025 to May 2026, with 7,594 to 18,735 eligible pages from 19 to 37 clients each month. The random forest uses 12 features, built from the listed month, the month before and the page's age.

| Risk | Safeguard |
|---|---|
| Using the future | Features stop on the last day of the listed month, and the model trains on earlier months only |
| Recognizing a client | Each client is scored by a model that never saw it (5 groups) |
| Changing the goal afterwards | The final test's success criteria were [committed](https://github.com/lara-taan/flyrank-ml-internship/commit/94ba06faf09da20bd99b12468bbcf6dec9ca75cc) before its results were opened |
| Mistaking luck for skill | Gaps are resampled 1,000 times by client |
| A test that misses leaks | A planted leak raised the model's AUC from 0.62 to 0.98, so leakage is visible |

The [paper](https://lara-taan.github.io/pagetriage/paper/) has the full method, and [`backtest.json`](results/backtest.json) has the numbers behind it.

## Getting started

Requires Python 3.11 or newer.

```bash
git clone https://github.com/lara-taan/pagetriage
cd pagetriage
pip install -e .
```

Try it on generated data, then on your own:

```bash
pagetriage sample --out sample.csv
pagetriage rank sample.csv --top 10
pagetriage rank my-data.csv --month 2026-05 --out review-list.csv
```

The input is a CSV with one row per page and day, covering at least one full month:

```csv
page,date,clicks,impressions,position
https://example.com/soup,2026-05-01,14,320,4.2
```

Search Console's standard export doesn't combine pages and dates. Its API and BigQuery export do.

<details>
<summary><b>Reproduce the backtest</b></summary>

<br>

The dataset is free but gated. [Request access](https://huggingface.co/datasets/FlyRank/internship-warehouse) and create a Hugging Face read token first.

```bash
pip install -e ".[research]"
export HF_TOKEN=your_read_token
pagetriage backtest --out my-results
```

</details>

<details>
<summary><b>Run the tests</b></summary>

<br>

The tests only use generated data. The JavaScript parity test needs Node.js and is skipped without it.

```bash
pip install -e ".[dev]"
pytest
```

</details>

## Limitations

- **It is not an early warning.** Every page on the list has already faded. For predicting a further fall, the rule is close to a coin flip (AUC 0.49 to 0.52).
- **It doesn't explain the cause.** Seasonality, technical faults and competitors can look the same in this data.
- **It doesn't show that a refresh works.** The effect of updating a page was never tested.
- **Only the final month was held out for the rule.** Its 35% limit was chosen on the March and April lists. The final month was also an easy one: 65% of all pages fell, so 98% is less impressive than it looks.
- **The evidence is narrow.** Six months can't separate seasons from real problems, and the three largest clients hold 54% to 75% of the pages. Pages with fewer than 10 clicks a month are left out.

## Data and license

The backtest uses the [FlyRank ML Internship dataset](https://huggingface.co/datasets/FlyRank/internship-warehouse), provided by [FlyRank](https://flyrank.ai). Its terms don't allow redistribution, so this repository contains only code and aggregate results. All websites in the demo are fictional.

Code is released under the [MIT License](LICENSE). IBM Plex is licensed under the [SIL Open Font License](docs/fonts/LICENSE.txt).

Built by [Lara Taan](https://github.com/lara-taan).
