"""Calendar helpers in plain Python (Phase 4, D-34)."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo


def _nth_weekday(year: int, month: int, weekday: int, n: int) -> date:
    """n-th given weekday (Mon=0) of a month; n=-1 means the last one."""
    if n > 0:
        d = date(year, month, 1)
        d += timedelta(days=(weekday - d.weekday()) % 7)
        return d + timedelta(weeks=n - 1)
    nxt = date(year + (month == 12), month % 12 + 1, 1)
    d = nxt - timedelta(days=1)
    return d - timedelta(days=(d.weekday() - weekday) % 7)


def us_federal_holidays(year: int) -> dict[date, str]:
    """US federal holidays on their calendar date (no observed-day shifts)."""
    mon, thu = 0, 3
    return {
        date(year, 1, 1): "new_year",
        _nth_weekday(year, 1, mon, 3): "mlk_day",
        _nth_weekday(year, 2, mon, 3): "presidents_day",
        _nth_weekday(year, 5, mon, -1): "memorial_day",
        date(year, 6, 19): "juneteenth",
        date(year, 7, 4): "independence_day",
        _nth_weekday(year, 9, mon, 1): "labor_day",
        _nth_weekday(year, 10, mon, 2): "columbus_day",
        date(year, 11, 11): "veterans_day",
        _nth_weekday(year, 11, thu, 4): "thanksgiving",
        date(year, 12, 25): "christmas",
    }


def holidays_between(start: date, end: date) -> list[date]:
    out = []
    for y in range(start.year, end.year + 1):
        out += [d for d in us_federal_holidays(y) if start <= d <= end]
    return sorted(out)


def nonexistent_local_hours(start: datetime, end: datetime, tz: str) -> list[datetime]:
    """Wall-clock hours in [start, end] that do not exist in `tz` (spring-forward gap).

    A naive local hour exists if converting it to UTC and back gives the same wall clock.
    """
    zone = ZoneInfo(tz)
    out = []
    h = start.replace(minute=0, second=0, microsecond=0)
    while h <= end:
        back = h.replace(tzinfo=zone).astimezone(UTC).astimezone(zone).replace(tzinfo=None)
        if back != h:
            out.append(h)
        h += timedelta(hours=1)
    return out
