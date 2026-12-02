"""Training steps shared by the Phase 4 training job and the Phase 5 retraining job (D-42)."""

from __future__ import annotations

from datetime import date

import pandas as pd

from nyc_taxi.training import baselines, metrics, model
from nyc_taxi.training.splits import fit_val_split


def between(df: pd.DataFrame, start: date, end: date) -> pd.DataFrame:
    return df[(df["pickup_date"] >= start) & (df["pickup_date"] <= end)]


def choose_candidate(train: pd.DataFrame, val: pd.DataFrame, on_candidate=None) -> dict:
    """Fit every candidate on train with early stopping on val; return the best by val WAPE.

    `on_candidate(params, val_wape, best_iteration)` is called for each (e.g. to log to MLflow).
    """
    best = None
    for cand in model.CANDIDATES:
        booster = model.fit(train, cand, model.MAX_ROUNDS, val)
        v = metrics.wape(val["trip_count"], model.predict(booster, val))
        if on_candidate:
            on_candidate(cand, v, booster.best_iteration)
        if best is None or v < best["val_wape"]:
            best = {"params": cand, "rounds": booster.best_iteration, "val_wape": v}
    return best


def backtest_month(df: pd.DataFrame, eval_start: date, eval_end: date, on_candidate=None) -> dict:
    """Train on everything before eval_start, forecast eval_start..eval_end.

    Returns the chosen settings, the eval rows with predictions for LightGBM and both baselines
    (columns pred_lightgbm, pred_historical_mean, pred_seasonal_naive) and the bucket map.
    The historical mean is refit on the same history, so both methods see the same data (D-42).
    """
    history = df[df["pickup_date"] < eval_start]
    ev = between(df, eval_start, eval_end).copy()
    split = fit_val_split(history["pickup_date"].min(), history["pickup_date"].max())
    train = between(history, split.train_start, split.train_end)
    val = between(history, split.val_start, split.val_end)
    fit_rows = between(history, split.train_start, split.val_end)

    chosen = choose_candidate(train, val, on_candidate)
    booster = model.fit(fit_rows, chosen["params"], chosen["rounds"])

    bucket_map = metrics.volume_buckets(fit_rows)
    ev["bucket"] = ev["pu_location_id"].map(bucket_map).fillna("quiet")
    ev["pred_lightgbm"] = model.predict(booster, ev)
    ev["pred_historical_mean"] = baselines.historical_mean(fit_rows, ev)
    ev["pred_seasonal_naive"] = baselines.seasonal_naive(ev)
    return {"split": split, "chosen": chosen, "eval": ev, "bucket_map": bucket_map, "booster": booster}


def wape_by_bucket(rows: list[dict]) -> dict[str, float]:
    return {r["bucket"]: r["wape"] for r in rows}
