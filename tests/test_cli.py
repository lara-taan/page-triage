import pandas as pd
import pytest

from pagetriage.cli import main


def test_sample_then_rank(tmp_path, capsys):
    data, out = tmp_path / "sample.csv", tmp_path / "list.csv"
    main(["sample", "--out", str(data)])
    main(["rank", str(data), "--top", "5", "--out", str(out)])
    assert "on the review list" in capsys.readouterr().out
    saved = pd.read_csv(out)
    assert list(saved["rank"]) == [1, 2, 3, 4, 5]
    assert saved["missing_clicks"].is_monotonic_decreasing


def test_errors_are_readable(tmp_path):
    main(["sample", "--out", str(tmp_path / "sample.csv")])
    with pytest.raises(SystemExit, match="doesn't cover all of 2026-06"):
        main(["rank", str(tmp_path / "sample.csv"), "--month", "2026-06"])
