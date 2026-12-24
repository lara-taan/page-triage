import pytest

from pagetriage.playbook import review_list
from pagetriage.sources import SearchConsoleCsv
from pagetriage.table import page_month


def make_list(path, month="2026-05"):
    return review_list(page_month(SearchConsoleCsv(path), month))


def fading(views_after=100, position_after=5.0):
    """10 clicks a day for 16 days, then 2 a day."""
    return lambda day: (10, 100, 5.0) if day <= 16 else (2, views_after, position_after)


def test_missing_clicks_by_hand(write_csv):
    # 16 x 10 + 15 x 2 = 190 clicks. A steady page has 190 x 15 / 31 = 91.9 of them late. This one has 30.
    row = make_list(write_csv({"a": fading()})).iloc[0]
    assert row["missing_clicks"] == pytest.approx(61.9)
    assert (row["early_per_day"], row["late_per_day"]) == (10, 2)


def test_steady_and_tiny_pages_stay_off_the_list(write_csv):
    path = write_csv(
        {"steady": lambda day: (10, 100, 5), "tiny": lambda day: (int(day <= 9), 10, 5), "fading": fading()}
    )
    assert list(make_list(path)["page"]) == ["fading"]


def test_35_percent_is_still_fading(write_csv):
    # 65 clicks early and 35 late = exactly 35%
    pages = {"on the limit": {1: 65, 31: 35}, "just above": {1: 64, 31: 36}}
    path = write_csv({name: lambda day, c=clicks: (c.get(day, 0), 100, 5) for name, clicks in pages.items()})
    assert list(make_list(path)["page"]) == ["on the limit"]


@pytest.mark.parametrize(
    ("story", "expected"),
    [
        (fading(), "Shown but not clicked"),
        (fading(views_after=50), "Shown less"),
        (fading(views_after=50, position_after=7.5), "Losing its place"),
        (fading(views_after=5), "Nearly gone"),
        (lambda day: (100 if day == 5 else 2, 100, 5), "One-day spike"),
    ],
)
def test_page_types(write_csv, story, expected):
    assert make_list(write_csv({"page": story})).iloc[0]["type"] == expected


def test_a_whole_site_fading_comes_first(write_csv):
    pages = {f"https://a.example/{i}": fading() if i < 8 else (lambda day: (10, 100, 5)) for i in range(20)}
    pages["https://b.example/one"] = fading()
    types = make_list(write_csv(pages)).set_index("page")["type"]
    assert types["https://b.example/one"] == "Shown but not clicked"
    assert set(types.drop("https://b.example/one")) == {"Whole site fading"}


def test_a_page_that_vanished_is_found(write_csv):
    # Search Console writes no rows at all for days without impressions
    row = make_list(write_csv({"gone": lambda day: (10, 100, 5) if day <= 16 else (0, 0, 0)})).iloc[0]
    assert (row["type"], row["late_per_day"]) == ("Nearly gone", 0)


def test_later_months_never_change_the_list(tmp_path, write_csv):
    path = write_csv({"a": fading(), "b": fading(views_after=50)})
    before = make_list(path)
    path.write_text(path.read_text() + "a,2026-06-01,5000,90000,1\nc,2026-06-02,5000,90000,1\n")
    assert make_list(path).equals(before)


def test_only_full_months_and_clear_errors(write_csv, tmp_path):
    path = write_csv({"a": fading()})
    path.write_text(path.read_text() + "a,2026-06-01,5,90,1\n")
    assert SearchConsoleCsv(path).full_months() == ["2026-05"]
    bad = tmp_path / "bad.csv"
    bad.write_text("page,clicks\na,1\n")
    with pytest.raises(ValueError, match="date, impressions, position"):
        SearchConsoleCsv(bad)
