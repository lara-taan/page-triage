"""The rule, the reasons and the first step for each page.

docs/js/engine.js does the same thing in the browser. tests/test_browser_engine.py checks that both agree.
"""

import numpy as np
import pandas as pd

from pagetriage.months import days_in
from pagetriage.table import LATE_DAYS

FADING_LIMIT = 0.35  # a page is fading when 35% or less of its clicks came in the last 15 days
MIN_MISSING = 10  # fewer missing clicks than this isn't worth a review

# The page types, in the order they are checked. The first one that fits wins, so cheap checks come first.
ACTIONS = {
    "Whole site fading": "Check the site once, not page by page",
    "Nearly gone": "Check that the page opens and is still in Google",
    "One-day spike": "Wait and look again next month",
    "Losing its place": "Compare it with the pages now above it, then decide on a refresh",
    "Shown less": "Check if people still search for this",
    "Shown but not clicked": "Look at the title and snippet, change little",
}


def add_rule(t: pd.DataFrame) -> pd.DataFrame:
    """Mark the fading pages and count their missing clicks.

    Missing clicks = what a steady page would have had in the last 15 days, minus what this page really had.
    """
    t = t.copy()
    days = days_in(t["month"].iloc[0]) if len(t) else 30
    t["fading"] = t["late_share"] <= FADING_LIMIT
    t["missing_clicks"] = (t["clicks"] * LATE_DAYS / days - t["late_clicks"]).where(t["fading"], 0).round(1)
    return t


def add_reasons(t: pd.DataFrame) -> pd.DataFrame:
    """Say how each page is fading, and what to check first."""
    t = t.copy()
    site = t.groupby("site")["fading"]
    codes = pd.DataFrame(
        {
            "whole_site_fading": (site.transform("mean") >= 0.40) & (site.transform("size") >= 20),
            "views_near_zero": t["views_vs_early"] <= 0.10,
            "one_day_spike": t["best_day_share"] >= 0.25,
            "views_falling": t["views_vs_early"].between(0.10, 0.80, inclusive="neither"),
            "position_dropped": t["position_change"] >= 2,
        }
    ).astype(bool)
    t["reasons"] = [" + ".join(codes.columns[row]) or "only_clicks_fell" for row in codes.to_numpy()]
    t["type"] = np.select(
        [
            codes["whole_site_fading"],
            codes["views_near_zero"],
            codes["one_day_spike"],
            codes["views_falling"] & codes["position_dropped"],
            codes["views_falling"],
        ],
        list(ACTIONS)[:5],
        default="Shown but not clicked",
    )
    t["first_step"] = t["type"].map(ACTIONS)
    return t


def review_list(t: pd.DataFrame) -> pd.DataFrame:
    """The ranked list: fading pages with enough missing clicks, the biggest loss first."""
    t = add_reasons(add_rule(t))
    t = t[t["fading"] & (t["missing_clicks"] >= MIN_MISSING)]
    t = t.sort_values(["missing_clicks", "page", "site"], ascending=[False, True, True]).reset_index(drop=True)
    t.insert(0, "rank", t.index + 1)
    return t
