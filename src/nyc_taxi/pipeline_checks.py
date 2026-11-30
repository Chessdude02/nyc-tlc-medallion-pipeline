"""Checks run after each pipeline update (Phase 3, D-30). Pure Python: inputs are counts already queried."""

from __future__ import annotations

# NYC taxi pickups are lowest before dawn and highest in the early evening (local time).
# If timestamps were shifted to UTC by mistake, these would move by 4-5 hours (D-26).
QUIET_HOURS_LOCAL = range(2, 7)  # 02:00-06:59
BUSY_HOURS_LOCAL = range(14, 22)  # 14:00-21:59

# Manhattan, Brooklyn, Queens and the Bronx have pickups every day; EWR and Staten Island may not.
MIN_BOROUGHS_PER_DAY = 4


def check_run(
    bronze_by_month: dict[str, int],
    landed_by_month: dict[str, int],
    silver_rows: int,
    quarantine_rows: int,
    trips_by_hour: dict[int, int],
    zone_hour_rows: int | None = None,
    zone_hour_rows_with_borough: int | None = None,
    daily_borough_rows: int | None = None,
    days_with_trips: int | None = None,
    zone_hour_trip_sum: int | None = None,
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

    # Gold enrichment (D-32): every zone-hour row must have a borough.
    if zone_hour_rows is not None and zone_hour_rows_with_borough != zone_hour_rows:
        problems.append(
            f"gold zone_hour_demand: {zone_hour_rows - (zone_hour_rows_with_borough or 0)} "
            f"of {zone_hour_rows} "
            "rows have no borough (zone join failed?)"
        )
    # Gold must be built from the finished silver table: its trips must add up to silver rows.
    if zone_hour_trip_sum is not None and zone_hour_trip_sum != silver_rows:
        problems.append(f"gold zone_hour_demand trips {zone_hour_trip_sum} != silver rows {silver_rows}")
    if daily_borough_rows is not None and days_with_trips:
        if daily_borough_rows < MIN_BOROUGHS_PER_DAY * days_with_trips:
            problems.append(
                f"gold daily_borough_summary: {daily_borough_rows} rows for {days_with_trips} days; "
                f"expected at least {MIN_BOROUGHS_PER_DAY} boroughs per day"
            )
    return problems
