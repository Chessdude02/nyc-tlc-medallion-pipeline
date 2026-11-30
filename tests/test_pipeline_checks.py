from nyc_taxi.pipeline_checks import check_run

HOURS_LOCAL = {h: 100 for h in range(24)} | {4: 10, 18: 500}


def test_all_good():
    assert check_run({"2026-01": 10}, {"2026-01": 10}, 8, 2, HOURS_LOCAL) == []


def test_accounting_and_landed_mismatch():
    p = check_run(
        {"2026-01": 10, "2026-02": 5}, {"2026-01": 10, "2026-02": 6, "2026-03": 7}, 9, 2, HOURS_LOCAL
    )
    text = " | ".join(p)
    assert "bronze 15 != silver 9 + quarantine 2" in text
    assert "2026-02: bronze rows 5 != landed rows 6" in text
    assert "2026-03: bronze rows 0 != landed rows 7" in text


def test_utc_shift_detected():
    shifted = {(h + 5) % 24: c for h, c in HOURS_LOCAL.items()}  # local -> UTC in winter
    p = check_run({"2026-01": 10}, {"2026-01": 10}, 10, 0, shifted)
    assert any("quietest pickup hour is 9:00" in x for x in p)
    assert any("busiest pickup hour is 23:00" in x for x in p)


def test_empty_silver():
    assert check_run({}, {}, 0, 0, {}) == ["silver has no trips"]


def test_gold_borough_checks():
    ok = check_run({"2026-01": 10}, {"2026-01": 10}, 10, 0, HOURS_LOCAL, 100, 100, 186, 31)
    assert ok == []
    # update 989067dc: every borough null, one daily row per day
    bad = check_run({"2026-01": 10}, {"2026-01": 10}, 10, 0, HOURS_LOCAL, 355392, 0, 90, 90)
    text = " | ".join(bad)
    assert "355392 of 355392 rows have no borough" in text
    assert "90 rows for 90 days" in text


def test_gold_trip_sum_must_equal_silver():
    p = check_run({"2026-01": 10}, {"2026-01": 10}, 10, 0, HOURS_LOCAL, zone_hour_trip_sum=7)
    assert p == ["gold zone_hour_demand trips 7 != silver rows 10"]
    assert check_run({"2026-01": 10}, {"2026-01": 10}, 10, 0, HOURS_LOCAL, zone_hour_trip_sum=10) == []
