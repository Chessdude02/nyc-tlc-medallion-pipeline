from datetime import date, datetime, timedelta

import pytest

from nyc_taxi.config import HORIZON_HOURS
from nyc_taxi.features import build

pytestmark = pytest.mark.spark


def gold(spark, rows):
    return spark.createDataFrame(rows, "pu_location_id int, pickup_hour timestamp_ntz, trip_count bigint")


def test_every_feature_is_at_least_horizon_old():
    for f in build.FEATURES:
        if f in build.FEATURE_MIN_AGE_HOURS:
            assert build.FEATURE_MIN_AGE_HOURS[f] >= HORIZON_HOURS, f
    lagged = {f for f in build.FEATURES if f.startswith(("lag_", "roll_", "same_"))}
    assert lagged <= set(build.FEATURE_MIN_AGE_HOURS)


def test_dense_grid_fills_zeros_and_skips_gap(spark):
    g = gold(spark, [(1, datetime(2026, 3, 8, 0), 5)])
    gap = [datetime(2026, 3, 8, 2)]
    d = build.dense_demand(g, [1, 2], datetime(2026, 3, 8, 0), datetime(2026, 3, 8, 3), gap)
    rows = {(r.pu_location_id, r.pickup_hour.hour): r.trip_count for r in d.collect()}
    assert len(rows) == 2 * 3  # 4 hours minus the missing 02:00
    assert rows[(1, 0)] == 5 and rows[(2, 0)] == 0 and rows[(1, 3)] == 0
    assert (1, 2) not in rows


def test_lags_rolling_and_calendar(spark):
    start = datetime(2026, 1, 1)
    hours = [start + timedelta(hours=i) for i in range(24 * 36)]
    g = gold(spark, [(7, h, i) for i, h in enumerate(hours)])  # trip_count = hour index
    d = build.dense_demand(g, [7], hours[0], hours[-1], [])
    f = {r.pickup_hour: r for r in build.add_features(d, [date(2026, 1, 19)]).collect()}
    t = start + timedelta(hours=700)
    r = f[t]
    assert r.lag_168 == 700 - 168 and r.lag_672 == 700 - 672
    assert r.same_hour_mean_4w == pytest.approx((532 + 364 + 196 + 28) / 4)
    assert r.roll_mean_24h_lag168 == pytest.approx(sum(range(700 - 191, 700 - 167)) / 24)
    assert r.roll_mean_168h_lag168 == pytest.approx(sum(range(700 - 335, 700 - 167)) / 168)
    # expanding same-slot mean: same weekday+hour, every week up to one week back
    assert r.slot_mean_all_lag168 == pytest.approx((28 + 196 + 364 + 532) / 4)
    assert r.zone_mean_all_lag168 == pytest.approx(sum(range(0, 700 - 167)) / (700 - 167))
    assert r.slot_weeks_lag168 == 4 and r.base_slot_mean == r.slot_mean_all_lag168
    early = f[start + timedelta(hours=10)]
    assert early.lag_168 is None and early.same_hour_mean_4w is None  # nothing a week back yet
    assert early.slot_weeks_lag168 == 0 and early.base_slot_mean == 0.0  # no history -> base 0
    mlk = f[datetime(2026, 1, 19, 9)]
    assert mlk.is_holiday == 1 and mlk.day_of_week == 2 and mlk.is_weekend == 0
    assert f[datetime(2026, 1, 3, 9)].is_weekend == 1  # Saturday


def test_lag_over_dst_gap_uses_clock_hours(spark):
    # Wall-clock lag across the spring-forward gap: the row a week after the missing hour has no lag_168.
    gap = datetime(2026, 3, 8, 2)
    start, end = datetime(2026, 3, 1), datetime(2026, 3, 16)
    g = gold(spark, [(1, start + timedelta(hours=i), 1) for i in range(24 * 15)])
    d = build.dense_demand(g, [1], start, end, [gap])
    f = {r.pickup_hour: r for r in build.add_features(d, []).collect()}
    assert f[gap + timedelta(hours=168)].lag_168 is None
    assert f[gap + timedelta(hours=169)].lag_168 == 1.0


def test_future_rows_are_null_and_get_week_old_lags(spark):
    start = datetime(2026, 1, 1)
    hist_end = start + timedelta(hours=24 * 14 - 1)
    g = gold(spark, [(5, start + timedelta(hours=i), 2) for i in range(24 * 14)])
    dense = build.dense_demand(g, [5], start, hist_end, [])
    fut_start, fut_end = hist_end + timedelta(hours=1), hist_end + timedelta(hours=168)
    full = build.with_future_hours(dense, [5], fut_start, fut_end, [])
    rows = {r.pickup_hour: r for r in build.add_features(full, []).collect()}
    assert len(rows) == 24 * 14 + 168
    last = rows[fut_end]
    assert last.trip_count is None
    assert last.lag_168 == 2.0  # comes from history, not from other future rows
    assert last.base_slot_mean == 2.0 and last.slot_weeks_lag168 == 2
