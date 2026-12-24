"""The fairness rules of the backtest, on a made-up warehouse with the same tables as the real one."""

import duckdb
import numpy as np
import pandas as pd
import pytest

from pagetriage import backtest
from pagetriage.playbook import add_rule
from pagetriage.sources import Warehouse
from pagetriage.table import add_answer, add_clues, page_month


@pytest.fixture(scope="module")
def warehouse(tmp_path_factory):
    root = tmp_path_factory.mktemp("warehouse")
    rng = np.random.default_rng(1)
    ids = [(f"site{s}", f"site{s}-page{p}") for s in range(6) for p in range(40)]
    level = dict(zip(ids, rng.uniform(2, 20, len(ids)), strict=True))
    con = duckdb.connect()
    for month in pd.period_range("2026-01", "2026-05", freq="M"):
        rows = []
        for site, page in ids:
            fades = rng.random() < 0.3
            for day in range(1, month.days_in_month + 1):
                views = rng.poisson(level[site, page] * 10 * (0.2 if fades and day > 15 else 1))
                clicks = rng.binomial(views, 0.1)
                rows.append([site, page, f"{month}-{day:02d}", views > 0, clicks, views, views * 4.0])
            level[site, page] *= 0.4 if fades else rng.uniform(0.9, 1.2)
        columns = ["client_hash_id", "content_hash_id", "report_date", "gsc_data_available",
                   "gsc_clicks", "gsc_impressions", "gsc_sum_position"]  # fmt: skip
        data = pd.DataFrame(rows, columns=columns).astype({"report_date": "datetime64[ns]"})
        copy = data[data["content_hash_id"] == "site0-page0"].assign(content_hash_id="site0-copy")
        short = data[data["content_hash_id"] == "site1-page1"].assign(content_hash_id="site1-short").iloc[1:]
        data = pd.concat([data, copy, short])  # noqa: F841 (DuckDB reads it by name)
        folder = root / "fact_content_daily_performance" / f"month={month}"
        folder.mkdir(parents=True)
        con.execute(f"COPY (SELECT * REPLACE (report_date::DATE AS report_date) FROM data) TO '{folder}/data.parquet'")
    created = pd.DataFrame(ids, columns=["client_hash_id", "content_hash_id"])  # noqa: F841
    con.execute(
        f"COPY (SELECT *, DATE '2025-06-01' AS content_created_date FROM created) TO '{root}/dim_content.parquet'"
    )
    return Warehouse(root)


@pytest.fixture(scope="module")
def tables(warehouse):
    created = warehouse.created_dates()
    return {
        month: add_answer(add_clues(add_rule(page_month(warehouse, month)), warehouse, created), warehouse)
        for month in ["2026-02", "2026-03", "2026-04"]
    }


def test_copies_and_missing_days_are_removed(warehouse):
    funnel = {}
    pages = set(page_month(warehouse, "2026-02", funnel)["page"])
    assert not {"site1-short"} & pages
    assert len({"site0-page0", "site0-copy"} & pages) == 1
    assert list(funnel["2026-02"].values()) == sorted(funnel["2026-02"].values(), reverse=True)


def test_the_answer_is_next_month_in_clicks_per_day(tables):
    t = tables["2026-02"]
    assert ((t["next_clicks"] / 31 < 0.8 * t["clicks"] / 28).astype(int) == t["still_down"]).all()


def test_the_model_only_trains_on_earlier_months_and_other_sites(tables, monkeypatch):
    test, past = tables["2026-04"], pd.concat([tables["2026-02"], tables["2026-03"]])
    seen = []

    class Spy:
        def fit(self, x, y):
            self.sites = set(past.reset_index(drop=True).loc[x.index, "site"])
            return self

        def predict_proba(self, x):
            seen.append((self.sites, set(test.loc[x.index, "site"])))
            return np.zeros((len(x), 2))

    monkeypatch.setattr(backtest, "model", Spy)
    backtest.model_scores(test, past.reset_index(drop=True))
    assert seen and all(not trained & scored for trained, scored in seen)
    with pytest.raises(AssertionError, match="future"):
        backtest.model_scores(tables["2026-02"], tables["2026-03"])


def test_the_backtest_runs_and_notices_a_planted_leak(warehouse, monkeypatch):
    monkeypatch.setattr(backtest, "FIRST", "2026-02")
    monkeypatch.setattr(backtest, "FINAL", "2026-04")
    monkeypatch.setattr(backtest, "EASY_MONTHS", ["2026-03"])
    monkeypatch.setattr(backtest, "ROUNDS", 20)
    results = backtest.run(warehouse, log=lambda _: None)
    assert "site0" not in str(results), "results may only hold totals"
    assert results["precision_at_50"]["The model"]["2026-02"] is None  # no earlier month to learn from
    easy = results["easy_and_fair_test"]["2026-03"]
    assert easy["Fair split with a planted leak"]["AUC"] > easy["Earlier months and other sites (fair)"]["AUC"]
