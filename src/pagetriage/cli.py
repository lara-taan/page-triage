"""The command line: `pagetriage sample`, `pagetriage rank` and `pagetriage backtest`."""

import argparse
import sys
from pathlib import Path

from pagetriage.playbook import review_list
from pagetriage.sources import HUGGING_FACE, SearchConsoleCsv, Warehouse
from pagetriage.table import page_month

SHOWN = ["rank", "page", "missing_clicks", "early_per_day", "late_per_day", "type", "first_step"]
SAVED = [
    "rank", "site", "page", "clicks", "missing_clicks", "early_per_day", "late_per_day", "views_vs_early",
    "position_change", "reasons", "type", "first_step",
]  # fmt: skip


def sample(args) -> None:
    from pagetriage.sample import make_sample

    data = make_sample()
    if args.web:
        text = data.to_csv(index=False, lineterminator="\n")
        Path(args.out).write_text(
            f"// Made-up websites, written by `pagetriage sample --web`\nwindow.SAMPLE_CSV = `{text}`;\n"
        )
    else:
        data.to_csv(args.out, index=False)
    print(f"Saved {len(data)} made-up rows to {args.out}")


def rank(args) -> None:
    source = SearchConsoleCsv(args.file)
    months = source.full_months()
    if args.month and args.month not in months:
        raise ValueError(f"The file doesn't cover all of {args.month}. Full months: {', '.join(months) or 'none'}")
    if not months:
        raise ValueError("The file needs at least one full month, from the first to the last day")
    month = args.month or months[-1]
    pages = page_month(source, month)
    found = review_list(pages)
    print(f"{month}: {len(pages)} pages with 10 or more clicks, {len(found)} on the review list")
    if len(found):
        print(found.head(args.top)[SHOWN].round(1).to_string(index=False))
    if args.out:
        found.head(args.top)[SAVED].round(3).to_csv(args.out, index=False)
        print(f"Saved to {args.out}")


def backtest(args) -> None:
    from pagetriage import backtest as test

    results = test.run(Warehouse(args.data))
    test.save(results, Path(args.out), Path(args.web) if args.web else None)
    print(f"Saved the results to {args.out}")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        prog="pagetriage", description="Find fading web pages and decide what to review first."
    )
    commands = parser.add_subparsers(required=True)

    p = commands.add_parser("sample", help="write a CSV with made-up websites to try the tool")
    p.add_argument("--out", default="sample.csv")
    p.add_argument("--web", action="store_true", help="write the JavaScript file that the web app uses")
    p.set_defaults(run=sample)

    p = commands.add_parser("rank", help="make a review list from daily Search Console data")
    p.add_argument("file", help="CSV with the columns page, date, clicks, impressions and position")
    p.add_argument("--month", help="for example 2026-05 (default: the last full month in the file)")
    p.add_argument("--top", type=int, default=50)
    p.add_argument("--out", help="save the list as a CSV")
    p.set_defaults(run=rank)

    p = commands.add_parser("backtest", help="repeat the six monthly tests (needs access to the dataset)")
    p.add_argument("--data", default=HUGGING_FACE, help="the dataset on Hugging Face, or a folder with a copy")
    p.add_argument("--out", default="results")
    p.add_argument("--web", help="also write the numbers for the web app to this file")
    p.set_defaults(run=backtest)

    args = parser.parse_args(argv)
    try:
        args.run(args)
    except (ValueError, FileNotFoundError) as error:
        sys.exit(f"Error: {error}")
