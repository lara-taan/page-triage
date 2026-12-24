"""Where the daily numbers come from.

Every source gives the same six columns, so the rest of the code never needs to know which one is used:

    site, page, date, clicks, views, sum_position

`sum_position` is (average position - 1) x views. It counts from 0 so that days can simply be added up.
"""

import os
import re
from pathlib import Path

import duckdb
import pandas as pd

from pagetriage.months import days_in, move

HUGGING_FACE = "hf://datasets/FlyRank/internship-warehouse"

# Names I accept for each column of a Search Console export (compared in lower case)
COLUMN_NAMES = {
    "page": ["page", "url", "top pages", "landing page"],
    "date": ["date", "day"],
    "clicks": ["clicks"],
    "views": ["impressions", "views"],
    "position": ["position", "average position", "avg. position"],
    "site": ["site", "property"],
}


class SearchConsoleCsv:
    """Daily Search Console data in a CSV file: one row for each page and day."""

    # Search Console leaves out days without impressions, so a missing day means zero and not "unknown"
    strict = False

    def __init__(self, path: str | Path):
        raw = pd.read_csv(path, encoding="utf-8-sig")
        names = {str(c).strip().lower(): c for c in raw.columns}
        found = {ours: next((names[n] for n in options if n in names), None) for ours, options in COLUMN_NAMES.items()}
        missing = [
            "impressions" if ours == "views" else ours
            for ours, column in found.items()
            if column is None and ours != "site"
        ]
        if missing:
            raise ValueError(f"The file needs these columns too: {', '.join(missing)}. It has: {', '.join(names)}")

        data = pd.DataFrame({ours: raw[column] for ours, column in found.items() if column is not None})
        data["page"] = data["page"].astype(str)
        data["date"] = pd.to_datetime(data["date"], format="%Y-%m-%d")
        for column in ["clicks", "views", "position"]:
            data[column] = pd.to_numeric(data[column])
        if "site" not in data:
            data["site"] = data["page"].map(site_of)
        data["site"] = data["site"].astype(str)
        data["sum_position"] = (data["position"] - 1) * data["views"]
        self.first_day, self.last_day = data["date"].min(), data["date"].max()

        self.con = duckdb.connect()
        self.con.register("uploaded", data)

    def daily(self, month: str) -> str:
        return f"""(SELECT site, page, date, SUM(clicks) AS clicks, SUM(views) AS views,
                           SUM(sum_position) AS sum_position
                    FROM uploaded WHERE strftime(date, '%Y-%m') = '{month}' GROUP BY ALL)"""

    def full_months(self) -> list[str]:
        """Months that the file covers from the first to the last day."""
        month, out = self.first_day.strftime("%Y-%m"), []
        while month <= self.last_day.strftime("%Y-%m"):
            start = pd.Timestamp(f"{month}-01")
            if self.first_day <= start and self.last_day >= start + pd.Timedelta(days=days_in(month) - 1):
                out.append(month)
            month = move(month, 1)
        return out


class Warehouse:
    """The FlyRank ML internship dataset, read straight from Hugging Face or from a local copy.

    The dataset is gated: ask for access on its page, then put a read token in HF_TOKEN.
    """

    strict = True

    def __init__(self, root: str = HUGGING_FACE):
        self.root = str(root).rstrip("/")
        self.con = duckdb.connect()
        if self.root.startswith("hf://"):
            token = os.environ.get("HF_TOKEN", "").strip()
            if not token:
                raise ValueError("Set HF_TOKEN to a Hugging Face read token first")
            self.con.execute("CREATE SECRET hf (TYPE huggingface, TOKEN '" + token.replace("'", "''") + "')")

    def daily(self, month: str) -> str:
        seen = "CASE WHEN gsc_data_available THEN"  # a page has no numbers on days without impressions
        return f"""(SELECT client_hash_id AS site, content_hash_id AS page, report_date AS date,
                           {seen} gsc_clicks END AS clicks, {seen} gsc_impressions END AS views,
                           {seen} gsc_sum_position END AS sum_position
                    FROM read_parquet('{self.root}/fact_content_daily_performance/month={month}/*.parquet'))"""

    def created_dates(self) -> pd.DataFrame:
        return self.con.execute(f"""
            SELECT client_hash_id AS site, content_hash_id AS page, content_created_date AS created
            FROM read_parquet('{self.root}/dim_content.parquet')""").df()


def site_of(page: str) -> str:
    """https://www.example.com/a -> www.example.com. Anything that isn't a full URL counts as one site."""
    match = re.match(r"^https?://([^/?#]+)", page, re.IGNORECASE)
    return match.group(1).lower() if match else "my site"
