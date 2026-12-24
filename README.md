![PageTriage: find the web pages that are losing Google clicks, and decide which ones to review first](docs/images/banner.png)

[![Tests](https://github.com/lara-taan/pagetriage/actions/workflows/tests.yml/badge.svg)](https://github.com/lara-taan/pagetriage/actions/workflows/tests.yml)

**[Try the web app](https://lara-taan.github.io/pagetriage/)** · **[Read the research paper](https://lara-taan.github.io/pagetriage/paper/)** · **[See the walkthrough](notebooks/walkthrough.ipynb)**

Pages that once did well in Google can quietly lose their clicks. On a big website that can be hundreds of pages, and nobody has time to check them all. PageTriage makes a ranked list of the pages to look at first, with a reason and a first step for each one.

I tested it on 78.8 million rows of real Google Search data. Over six months, **80% to 98% of its top 50 pages were still down a month later**. A random pick gets 29% to 65%.

![The review list in the web app, with one page selected](docs/images/list.png)

## What I built

- **A web app** that ranks pages in your browser. It opens with made-up websites, and you can load your own Search Console data. Your file never leaves your computer.
- **A Python package** with a command line tool that does the same for a CSV file.
- **A backtest** that replays six months, and compares a simple rule with a machine learning model.
- **A research paper** that explains the method, the results and the limits.

## How it works

1. **Compare.** For each page, I compare the last 15 days of the month with the days before.
2. **Find.** A page is *fading* when 35% or less of its clicks came in those last 15 days. A steady page has about half.
3. **Rank.** Pages are ordered by *missing clicks*: what a steady page would have had, minus what this one really had.
4. **Explain.** Each page gets a type and a first step:

| What happened | First step |
|---|---|
| Most of the website is fading | Check the site once, not page by page |
| Google almost stopped showing the page | Check that it opens and is still in Google |
| One great day, then back to normal | Wait and look again next month |
| Fewer views and a lower position | Compare it with the pages now above it, then decide on a refresh |
| Fewer views, same position | Check if people still search for this |
| Same views, fewer clicks | Look at the title and snippet, change little |

## Does it work?

I made each list on the last day of a month and checked it one month later. A page is "still down" when its clicks per day are more than 20% lower.

![Line chart: how many of the top 50 pages were still down a month later, for each list and month](results/backtest.png)

| Top 50 pages still down | Dec | Jan | Feb | Mar | Apr | May (final test) |
|---|---|---|---|---|---|---|
| **The rule** | 92% | 82% | 82% | 82% | 80% | 98% |
| Random forest model | – | 72% | 90% | 76% | 98% | 98% |
| Random pick | 32% | 29% | 42% | 53% | 43% | 65% |

**I trained a machine learning model, and then I didn't use it.** It tied with the rule in the final test, and 49 of its 50 pages came from one website. The rule spread its picks more, and anyone can see why a page is on the list.

**How I kept the test fair**

- The model only trains on earlier months and on *other* websites, never the ones it is tested on.
- With an easy random split, the same model looked better than the rule in March (88% against 82%). With the fair test it got 76%.
- I planted next month's answer in the data on purpose. The model's AUC jumped from 0.62 to 0.98, so the test does notice a leak.
- I wrote my plan for the final test before I opened its results.

## What it can't do

- It finds pages that **have already faded**. It is not an early warning.
- It doesn't know why a page faded. A season and a broken page can look the same.
- I never tested if refreshing a page brings its clicks back.
- Six months is less than a year, and a few websites hold most of the pages. Other websites could give other numbers.

## Run it yourself

You need Python 3.11 or newer.

```bash
git clone https://github.com/lara-taan/pagetriage
cd pagetriage
pip install -e .

pagetriage sample --out sample.csv         # made-up websites to try it with
pagetriage rank sample.csv --top 10        # print the review list
pagetriage rank my-data.csv --out list.csv # your own data, saved as a CSV
```

Your file needs one row for each page and day, with the columns `page`, `date`, `clicks`, `impressions` and `position`, for at least one full month. The normal Search Console export doesn't give pages and dates together, but its API and BigQuery export do.

**Repeat the backtest.** The dataset is free, but you have to [ask for access](https://huggingface.co/datasets/FlyRank/internship-warehouse) first.

```bash
pip install -e ".[research]"
export HF_TOKEN=your_read_token
pagetriage backtest --out my-results
```

**Run the tests.** They use made-up data only, so they need no access. The browser check needs Node.js.

```bash
pip install -e ".[dev]"
pytest
```

## What's inside

```text
src/pagetriage/
  sources.py    reads a Search Console CSV or the research dataset
  table.py      turns daily rows into one row per page, without looking ahead
  playbook.py   the rule, the reasons and the first steps
  backtest.py   the six monthly tests, the model and the fairness checks
  sample.py     the made-up websites
  cli.py        the command line
docs/           the web app and the paper (GitHub Pages)
notebooks/      a walkthrough, step by step
results/        the numbers and the chart from the backtest, totals only
tests/          the rule by hand, the fairness rules, and Python against the browser
```

The rule exists twice, in Python and in JavaScript, so that the web app needs no server. A test runs both on the same data and fails if they ever give different lists.

**Tools:** Python, DuckDB, pandas, scikit-learn, plain JavaScript, pytest, GitHub Actions.

## Data and credit

The backtest is built on the [FlyRank ML Internship dataset](https://huggingface.co/datasets/FlyRank/internship-warehouse), which I worked with during my machine learning internship. Thank you to [FlyRank](https://flyrank.ai) for the data. The names in it are replaced by codes, and its terms don't allow sharing the raw data, so this repository only has code and totals. Every website in the example is made up.

The code is under the [MIT license](LICENSE). The IBM Plex fonts are under the [SIL Open Font License](docs/fonts/LICENSE.txt).

Made by [Lara Taan](https://github.com/lara-taan).
