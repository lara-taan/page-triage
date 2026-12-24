"""One row per page: what happened during one month.

Nothing here opens a later month, so a list made from this table can't see the future.
"""

import numpy as np
import pandas as pd

from pagetriage.months import days_in, move

KEYS = ["site", "page"]
MIN_CLICKS = 10  # below this, one click more or less changes everything
LATE_DAYS = 15  # "late" always means the last 15 days of the month


def page_month(source, month: str, funnel: dict | None = None) -> pd.DataFrame:
    """Add up the days of each page. A dict given as `funnel` gets the number of pages left after each filter."""
    days = days_in(month)
    late = f"DAY(date) > {days - LATE_DAYS}"
    t = source.con.execute(f"""
        SELECT site, page, COUNT(*) AS days_in_table,
               SUM(clicks) AS clicks, SUM(views) AS views, SUM(sum_position) AS sum_position,
               COALESCE(SUM(clicks)       FILTER (WHERE {late}), 0) AS late_clicks,
               COALESCE(SUM(views)        FILTER (WHERE {late}), 0) AS late_views,
               COALESCE(SUM(sum_position) FILTER (WHERE {late}), 0) AS late_sum_position,
               COALESCE(SUM(clicks) FILTER (WHERE DAY(date) > {days - 7}), 0) AS last_week_clicks,
               MAX(clicks) AS best_day, COUNT(*) FILTER (WHERE clicks > 0) AS click_days
        FROM {source.daily(month)}
        GROUP BY site, page ORDER BY site, page""").df()

    steps = {"all pages": len(t), "seen in Google at least once": int((t["views"] > 0).sum())}
    t = t[t["clicks"] >= MIN_CLICKS]
    steps[f"{MIN_CLICKS} or more clicks"] = len(t)
    if source.strict:
        t = t[t["days_in_table"] == days]
        steps["a row for every day"] = len(t)
        # Same site and exactly the same numbers = one page saved under many IDs
        t = t.drop_duplicates(["site", "clicks", "views", "sum_position", "late_clicks"])
        steps["copies removed"] = len(t)
    if funnel is not None:
        funnel[month] = steps

    t = t.reset_index(drop=True)
    early_days, early_views = days - LATE_DAYS, t["views"] - t["late_views"]
    early_position = (t["sum_position"] - t["late_sum_position"]) / early_views
    t["early_per_day"] = (t["clicks"] - t["late_clicks"]) / early_days
    t["late_per_day"] = t["late_clicks"] / LATE_DAYS
    t["late_share"] = t["late_clicks"] / t["clicks"]
    t["views_vs_early"] = (t["late_views"] / LATE_DAYS) / (early_views / early_days)  # 1 = no change
    t["position_change"] = t["late_sum_position"] / t["late_views"] - early_position  # plus = moved down
    t["best_day_share"] = t["best_day"] / t["clicks"]
    t["month"] = month
    return t


def total_clicks(source, month: str, name: str) -> pd.DataFrame:
    return source.con.execute(f"""
        SELECT site, page, COALESCE(SUM(clicks), 0) AS {name} FROM {source.daily(month)} GROUP BY ALL""").df()


def add_clues(t: pd.DataFrame, source, created: pd.DataFrame) -> pd.DataFrame:
    """The 12 clues of the machine learning model. They use this month and the month before."""
    month = t["month"].iloc[0]
    days, before = days_in(month), move(month, -1)
    t = t.merge(total_clicks(source, before, "clicks_before"), on=KEYS, how="left").merge(created, on=KEYS, how="left")
    t["log_clicks"], t["log_views"] = np.log1p(t["clicks"]), np.log1p(t["views"])
    t["click_rate"] = t["clicks"] / t["views"]
    t["avg_position"] = t["sum_position"] / t["views"] + 1
    t["late_click_ratio"] = t["late_share"] / (LATE_DAYS / days)  # 1 = steady
    t["late_view_ratio"] = t["late_views"] / t["views"] / (LATE_DAYS / days)
    t["last_week_ratio"] = t["last_week_clicks"] / t["clicks"] / (7 / days)
    t["days_with_clicks"] = t["click_days"] / days
    t["vs_last_month"] = (t["clicks"] / days / (t["clicks_before"] / days_in(before))).replace(np.inf, np.nan)
    t["age_days"] = (pd.Period(month, "M").end_time.normalize() - pd.to_datetime(t["created"])).dt.days
    return t


def add_answer(t: pd.DataFrame, source) -> pd.DataFrame:
    """The answer, only for testing: is the page more than 20% down in clicks per day the month after?"""
    month = t["month"].iloc[0]
    after = move(month, 1)
    t = t.merge(total_clicks(source, after, "next_clicks"), on=KEYS, how="left")
    t["next_per_day"] = t["next_clicks"].fillna(0) / days_in(after)
    t["still_down"] = (t["next_per_day"] / (t["clicks"] / days_in(month)) < 0.8).astype(int)
    return t
