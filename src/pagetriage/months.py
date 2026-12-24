"""Small helpers for months written as "2026-05"."""

import pandas as pd


def days_in(month: str) -> int:
    return pd.Period(month, "M").days_in_month


def move(month: str, steps: int) -> str:
    """The month `steps` later (or earlier, if negative)."""
    return str(pd.Period(month, "M") + steps)


def month_range(first: str, last: str) -> list[str]:
    return [str(m) for m in pd.period_range(first, last, freq="M")]
