"""Time-based train / validation / test split (Phase 4, D-35). Plain Python dates."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta


@dataclass(frozen=True)
class Split:
    train_start: date
    train_end: date
    val_start: date
    val_end: date
    test_start: date
    test_end: date

    def as_dict(self) -> dict[str, str]:
        return {k: v.isoformat() for k, v in self.__dict__.items()}


def time_split(first_day: date, last_day: date, warmup_days: int = 7, val_days: int = 14,
               test_days: int = 14) -> Split:
    """Last `test_days` = test, the `val_days` before = validation, the rest after warm-up = train.

    Warm-up: the first `warmup_days` have no lag_168 yet, so they are not trained on.
    Splits never overlap and are in time order, so nothing from the future is used.
    """
    test_end = last_day
    test_start = test_end - timedelta(days=test_days - 1)
    val_end = test_start - timedelta(days=1)
    val_start = val_end - timedelta(days=val_days - 1)
    train_end = val_start - timedelta(days=1)
    train_start = first_day + timedelta(days=warmup_days)
    if train_start > train_end:
        raise ValueError(f"not enough days between {first_day} and {last_day} for this split")
    return Split(train_start, train_end, val_start, val_end, test_start, test_end)
