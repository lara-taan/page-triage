"""Replay the past: make every list as if it was the last day of the month, then check it one month later."""

import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import GroupKFold, KFold
from sklearn.pipeline import make_pipeline

from pagetriage.months import month_range
from pagetriage.playbook import ACTIONS, add_rule, review_list
from pagetriage.table import add_answer, add_clues, page_month

SEED = 42
FIRST, FINAL = "2025-12", "2026-05"
EASY_MONTHS, ROUNDS = ["2026-03", "2026-04"], 1000
CLUES = [
    "log_clicks", "log_views", "click_rate", "avg_position", "late_click_ratio", "late_view_ratio",
    "last_week_ratio", "best_day_share", "days_with_clicks", "position_change", "vs_last_month", "age_days",
]  # fmt: skip
RANDOM, LISTS = "Random pick", ["Most clicks", "The rule", "Lowest late share", "The model"]


def model():
    forest = RandomForestClassifier(n_estimators=300, min_samples_leaf=20, n_jobs=-1, random_state=SEED)
    return make_pipeline(SimpleImputer(strategy="median"), forest)


def model_scores(test, past, earlier_months=True, other_sites=True, clues=CLUES) -> pd.Series:
    """Score every page of one month with a model that never saw it.

    The two switches are the two protections. The fair test keeps both on: train on earlier months only, and
    on other sites only. I turn them off on purpose in `easy_and_fair` to show how much an easy test flatters.
    """
    if earlier_months:
        assert past["month"].max() < test["month"].min(), "the model would see the future"
    folds = (
        GroupKFold(n_splits=5).split(test, groups=test["site"])
        if other_sites
        else KFold(n_splits=5, shuffle=True, random_state=SEED).split(test)
    )
    chance = pd.Series(0.0, index=test.index)
    for rest, rows in folds:
        group = test.iloc[rows]
        train = past if earlier_months else test.iloc[rest]
        if other_sites:
            train = train[~train["site"].isin(group["site"])]
        chance[group.index] = model().fit(train[clues], train["still_down"]).predict_proba(group[clues])[:, 1]
    return chance


def add_lists(t: pd.DataFrame, past: pd.DataFrame) -> pd.DataFrame:
    """One score per list. A higher score means a higher place."""
    t = t.copy()
    t["Most clicks"], t["The rule"], t["Lowest late share"] = (
        t["clicks"],
        t["missing_clicks"],
        -t["late_share"],
    )
    t["The model"] = model_scores(t, past) if len(past) else np.nan
    return t


def top(t: pd.DataFrame, name: str, k: int = 50) -> pd.DataFrame:
    return t.sort_values([name, "page"], ascending=[False, True]).head(k)


def tested(t: pd.DataFrame) -> list[str]:
    return [name for name in LISTS if t[name].notna().all()]


def score(t: pd.DataFrame) -> pd.DataFrame:
    base = t["still_down"].mean()
    rows = {RANDOM: {"precision@50": base, "precision@500": base, "AUC": 0.5}}
    for name in tested(t):
        best = top(t, name)
        biggest = best["site"].value_counts()
        rows[name] = {
            "precision@50": best["still_down"].mean(),
            "precision@500": top(t, name, 500)["still_down"].mean(),
            "AUC": roc_auc_score(t["still_down"], t[name]),
            "precision@50 without its biggest site": top(t[t["site"] != biggest.index[0]], name)["still_down"].mean(),
            "places of its biggest site": biggest.iloc[0],
            "typical clicks": best["clicks"].median(),
            "missing clicks": best["missing_clicks"].sum(),
        }
    return pd.DataFrame(rows).T


def gap_ranges(t: pd.DataFrame, pairs: list[tuple[str, str]], rounds: int) -> pd.DataFrame:
    """How much of a gap could be luck? Draw the sites again at random, many times, and look at the range."""
    rng = np.random.default_rng(SEED)
    groups = [g for _, g in t[["site", "page", "still_down", *LISTS]].groupby("site")]
    gaps = {pair: [] for pair in pairs}
    for _ in range(rounds):
        world = pd.concat([groups[i] for i in rng.integers(0, len(groups), len(groups))])
        value = {name: top(world, name)["still_down"].mean() for name in LISTS} | {RANDOM: world["still_down"].mean()}
        for a, b in pairs:
            gaps[a, b].append(100 * (value[a] - value[b]))
    return pd.DataFrame(
        {f"{a} minus {b}": {"low": np.quantile(g, 0.025), "high": np.quantile(g, 0.975)} for (a, b), g in gaps.items()}
    ).T


def easy_and_fair(tables: dict, month: str) -> pd.DataFrame:
    """The same model and pages with an easy test and the fair one, plus a leak that I plant on purpose."""
    t = tables[month]
    past = pd.concat([p for m, p in tables.items() if m < month])
    leaky, leaky_past = (x.assign(leak=np.log1p(x["next_clicks"].fillna(0))) for x in (t, past))
    ways = {
        "Random split (easy)": model_scores(t, past, earlier_months=False, other_sites=False),
        "Earlier months and other sites (fair)": t["The model"],
        "Fair split with a planted leak": model_scores(leaky, leaky_past, clues=[*CLUES, "leak"]),
        "The rule, no training": t["The rule"],
    }
    out = {}
    for name, chance in ways.items():
        x = t.assign(chance=chance)
        out[name] = {
            "precision@50": top(x, "chance")["still_down"].mean(),
            "AUC": roc_auc_score(x["still_down"], x["chance"]),
        }
    return pd.DataFrame(out).T


def fell_further(t: pd.DataFrame) -> dict:
    """Can a list see a fall that hasn't happened yet? AUC for falling below the level of the last 15 days."""
    t = t[t["late_clicks"] >= 10]
    answer = (t["next_per_day"] < 0.8 * t["late_per_day"]).astype(int)
    return {name: roc_auc_score(answer, t[name]) for name in tested(t)}


def page_types(lists: list[pd.DataFrame]) -> pd.DataFrame:
    t = pd.concat(lists)
    rows = {name: t[t["type"] == name] for name in ACTIONS} | {"All listed pages": t}
    return pd.DataFrame({k: {"pages": len(g), "still down": g["still_down"].mean()} for k, g in rows.items()}).T


def run(source, log=print) -> dict:
    """The whole backtest. Returns only totals: no page or site ever leaves this function."""
    months, created, funnel, tables = month_range(FIRST, FINAL), source.created_dates(), {}, {}
    for month in months:
        t = add_clues(add_rule(page_month(source, month, funnel)), source, created)
        past = pd.concat(tables.values()) if tables else pd.DataFrame()
        t = add_lists(t, past)  # every list is fixed here, before its answer is opened
        tables[month] = add_answer(t, source)
        log(f"{month}: {len(t)} pages, {t['site'].nunique()} sites")

    scores = {m: score(t) for m, t in tables.items()}
    precision = pd.DataFrame({m: s["precision@50"] for m, s in scores.items()}).loc[[RANDOM, *LISTS]]
    lead = 100 * (precision.loc[LISTS] - precision.loc[RANDOM])
    log("Checking how much of the final test could be luck")
    pairs = [(name, RANDOM) for name in LISTS] + [
        ("The model", "The rule"),
        ("Lowest late share", "The rule"),
    ]
    lists = {m: review_list(t) for m, t in tables.items()}
    return {
        "months": months,
        "pages_after_each_filter": funnel,
        "sites": {m: int(t["site"].nunique()) for m, t in tables.items()},
        "precision_at_50": as_dict(precision),
        "smallest_lead_over_random_points": as_dict(lead.min(axis=1).to_frame("points"), 1),
        "all_measures": {m: as_dict(s) for m, s in scores.items()},
        "final_test_gap_ranges_points": as_dict(gap_ranges(tables[FINAL], pairs, ROUNDS), 1),
        "easy_and_fair_test": {m: as_dict(easy_and_fair(tables, m)) for m in EASY_MONTHS},
        "auc_for_falling_further": {m: as_dict(pd.DataFrame({"auc": fell_further(t)})) for m, t in tables.items()},
        "page_types": {
            "five earlier months": as_dict(page_types([t for m, t in lists.items() if m != FINAL])),
            "final test": as_dict(page_types([lists[FINAL]])),
        },
    }


def as_dict(t: pd.DataFrame, digits: int = 3) -> dict:
    return json.loads(t.astype(float).round(digits).to_json(orient="index"))


def save(results: dict, folder: Path, web: Path | None = None) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "backtest.json").write_text(json.dumps(results, indent=2) + "\n")
    chart(results, folder / "backtest.png")
    if web:
        small = {k: results[k] for k in ["months", "precision_at_50"]}
        web.write_text(f"window.BACKTEST = {json.dumps(small)};\n")


def chart(results: dict, path: Path) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    colors = {"The rule": "#257de0", "The model": "#f47230", "Lowest late share": "#00b894",
              "Most clicks": "#8a8a8a", RANDOM: "#191919"}  # fmt: skip
    names = [pd.Period(m, "M").strftime("%b %Y") for m in results["months"]]
    fig, ax = plt.subplots(figsize=(8, 4.2))
    for name, color in colors.items():
        values = [np.nan if v is None else 100 * v for v in results["precision_at_50"][name].values()]
        ax.plot(names, values, color=color, linewidth=3 if name == "The rule" else 2, marker="o", markersize=6,
                linestyle="--" if name == RANDOM else "-", label=name)  # fmt: skip
    ax.set(ylim=(0, 105), ylabel="Top 50 still down a month later (%)", xlabel="Month the list was made")
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="y", color="#e4e4e4")
    ax.legend(frameon=False, ncol=3, loc="upper center", bbox_to_anchor=(0.5, 1.22))
    fig.savefig(path, dpi=200, bbox_inches="tight", facecolor="white")
    plt.close(fig)
