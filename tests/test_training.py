from datetime import date

import numpy as np
import pandas as pd
import pytest

from nyc_taxi.training import baselines, metrics
from nyc_taxi.training.splits import time_split


def test_time_split_first_quarter_2026():
    s = time_split(date(2026, 1, 1), date(2026, 3, 31))
    assert (s.train_start, s.train_end) == (date(2026, 1, 8), date(2026, 3, 3))
    assert (s.val_start, s.val_end) == (date(2026, 3, 4), date(2026, 3, 17))
    assert (s.test_start, s.test_end) == (date(2026, 3, 18), date(2026, 3, 31))


def test_time_split_too_short():
    with pytest.raises(ValueError):
        time_split(date(2026, 1, 1), date(2026, 1, 30))


def test_metrics():
    y, p = [10, 0, 5], [8, 1, 5]
    assert metrics.mae(y, p) == pytest.approx(1.0)
    assert metrics.rmse(y, p) == pytest.approx(np.sqrt(5 / 3))
    assert metrics.wape(y, p) == pytest.approx(3 / 15)
    assert np.isnan(metrics.wape([0, 0], [1, 1]))


def test_volume_buckets_use_fit_mean():
    fit = pd.DataFrame({"pu_location_id": [z for z in range(1, 11) for _ in range(2)],
                        "trip_count": [z for z in range(1, 11) for _ in range(2)]})
    b = metrics.volume_buckets(fit)
    assert [z for z, v in b.items() if v == "busy"] == [10, 9]
    assert sum(v == "mid" for v in b.values()) == 3 and sum(v == "quiet" for v in b.values()) == 5


def test_evaluate_groups():
    df = pd.DataFrame({"trip_count": [10, 0, 4], "p": [9, 0, 6], "bucket": ["busy", "quiet", "quiet"]})
    rows = {r["bucket"]: r for r in metrics.evaluate(df, "p")}
    assert rows["all"]["wape"] == pytest.approx(3 / 14)
    assert rows["quiet"]["wape"] == pytest.approx(2 / 4)
    assert "mid" not in rows


def test_baselines():
    fit = pd.DataFrame({"pu_location_id": [1, 1, 1], "day_of_week": [2, 2, 3], "hour_of_day": [8, 8, 8],
                        "trip_count": [4, 6, 10]})
    df = pd.DataFrame({"pu_location_id": [1, 1, 2], "day_of_week": [2, 4, 2], "hour_of_day": [8, 8, 8],
                       "lag_168": [3.0, np.nan, 1.0]})
    assert list(baselines.historical_mean(fit, df)) == [5.0, pytest.approx(20 / 3), 0.0]
    assert list(baselines.seasonal_naive(df)) == [3.0, 0.0, 1.0]


def test_model_corrects_base_and_never_negative():
    pytest.importorskip("lightgbm")
    from nyc_taxi.features.build import BASE, FEATURES
    from nyc_taxi.training import model

    rng = np.random.default_rng(0)
    n = 4000
    df = pd.DataFrame({f: rng.random(n) for f in FEATURES})
    df["pu_location_id"] = rng.integers(1, 6, n)
    df["hour_of_day"] = rng.integers(0, 24, n)
    df[BASE] = df["slot_mean_all_lag168"] * 10
    # truth = base + a pattern the base misses (evening bump) + noise
    df["trip_count"] = np.round(df[BASE] + (df["hour_of_day"] > 16) * 5 + rng.normal(0, 0.5, n)).clip(0)
    train, val = df.iloc[:3000], df.iloc[3000:]
    booster = model.fit(train, {"objective": "regression_l1", "num_leaves": 15}, 300, val)
    pred = model.predict(booster, val)
    assert (pred >= 0).all()
    assert metrics.wape(val["trip_count"], pred) < metrics.wape(val["trip_count"], val[BASE])


def test_model_target_is_correction_to_base():
    from nyc_taxi.features.build import BASE, FEATURES
    from nyc_taxi.training import model

    df = pd.DataFrame({f: [1.0] for f in FEATURES} | {"pu_location_id": [3], BASE: [4.0], "trip_count": [7]})
    _, y = model.to_xy(df)
    assert list(y) == [3.0]


def test_fit_val_split_uses_last_days_as_validation():
    from nyc_taxi.training.splits import fit_val_split

    s = fit_val_split(date(2026, 1, 1), date(2026, 3, 31))
    assert (s.train_start, s.train_end) == (date(2026, 1, 8), date(2026, 3, 17))
    assert (s.val_start, s.val_end) == (date(2026, 3, 18), date(2026, 3, 31))
    assert s.test_start > s.test_end  # empty test part


def test_backtest_month_trains_only_on_history():
    pytest.importorskip("lightgbm")
    from datetime import timedelta

    from nyc_taxi.features.build import BASE, FEATURES
    from nyc_taxi.training import workflow

    rng = np.random.default_rng(3)
    days = [date(2026, 1, 1) + timedelta(days=i) for i in range(70)]
    rows = []
    for d in days:
        for z in (1, 2, 3):
            for h in (8, 18):
                dow = d.isoweekday() % 7 + 1
                rows.append({"pickup_date": d, "pu_location_id": z, "hour_of_day": h, "day_of_week": dow})
    df = pd.DataFrame(rows)
    for f in FEATURES:
        if f not in df:
            df[f] = rng.random(len(df))
    df[BASE] = df["pu_location_id"] * 5.0 + (df["hour_of_day"] == 18) * 3
    df["trip_count"] = np.round(df[BASE] + rng.normal(0, 1, len(df))).clip(0)
    eval_start, eval_end = date(2026, 3, 1), date(2026, 3, 11)
    out = workflow.backtest_month(df, eval_start, eval_end)
    assert out["split"].val_end == date(2026, 2, 28)  # history stops the day before the eval month
    ev = out["eval"]
    assert ev["pickup_date"].min() == eval_start and len(ev) == 11 * 6
    assert {"pred_lightgbm", "pred_historical_mean", "pred_seasonal_naive", "bucket"} <= set(ev.columns)
