"""Checks run after each pipeline update (Phase 3, D-30). Pure Python: inputs are counts already queried."""

from __future__ import annotations

# NYC taxi pickups are lowest before dawn and highest in the early evening (local time).
# If timestamps were shifted to UTC by mistake, these would move by 4-5 hours (D-26).
QUIET_HOURS_LOCAL = range(2, 7)  # 02:00-06:59
BUSY_HOURS_LOCAL = range(14, 22)  # 14:00-21:59


def check_run(
    bronze_by_month: dict[str, int],
    landed_by_month: dict[str, int],
    silver_rows: int,
    quarantine_rows: int,
    trips_by_hour: dict[int, int],
) -> list[str]:
    """Return a list of problems (empty = all checks pass)."""
    problems: list[str] = []
    bronze_rows = sum(bronze_by_month.values())

    if bronze_rows != silver_rows + quarantine_rows:
        problems.append(
            f"row accounting: bronze {bronze_rows} != silver {silver_rows} + quarantine {quarantine_rows}"
        )

    for month in sorted(set(bronze_by_month) | set(landed_by_month)):
        b, landed = bronze_by_month.get(month, 0), landed_by_month.get(month, 0)
        if b != landed:
            problems.append(f"month {month}: bronze rows {b} != landed rows {landed}")

    if trips_by_hour:
        quietest = min(trips_by_hour, key=trips_by_hour.get)
        busiest = max(trips_by_hour, key=trips_by_hour.get)
        if quietest not in QUIET_HOURS_LOCAL:
            problems.append(f"quietest pickup hour is {quietest}:00; expected 02-06 local (timestamp shift?)")
        if busiest not in BUSY_HOURS_LOCAL:
            problems.append(f"busiest pickup hour is {busiest}:00; expected 14-21 local (timestamp shift?)")
    else:
        problems.append("silver has no trips")
    return problems
