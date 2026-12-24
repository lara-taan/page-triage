import pandas as pd
import pytest

from pagetriage.months import days_in


@pytest.fixture
def write_csv(tmp_path):
    """Write a small Search Console file. `pages` maps a page to a function: day -> (clicks, impressions, position)."""

    def write(pages, month="2026-05"):
        rows = []
        for page, story in pages.items():
            for day in range(1, days_in(month) + 1):
                clicks, views, position = story(day)
                if views:
                    rows.append([page, f"{month}-{day:02d}", clicks, views, position])
        path = tmp_path / "data.csv"
        columns = ["page", "date", "clicks", "impressions", "position"]
        pd.DataFrame(rows, columns=columns).to_csv(path, index=False)
        return path

    return write
