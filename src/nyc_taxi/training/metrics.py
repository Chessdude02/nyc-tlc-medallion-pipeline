"""Forecast error metrics and zone volume buckets (Phase 4, D-36). numpy/pandas only."""

from __future__ import annotations

import numpy as np
import pandas as pd

BUCKETS = ("busy", "mid", "quiet")
BUSY_SHARE, MID_SHARE = 0.20, 0.30  # top 20% of zones by volume = busy, next 30% = mid, rest = quiet


def mae(y, p) -> float:
    return float(np.mean(np.abs(np.asarray(y, float) - np.asarray(p, float))))


def rmse(y, p) -> float:
    return float(np.sqrt(np.mean((np.asarray(y, float) - np.asarray(p, float)) ** 2)))


def wape(y, p) -> float:
    """Sum of absolute errors / sum of actuals. Undefined (nan) when actuals sum to 0."""
    y, p = np.asarray(y, float), np.asarray(p, float)
    total = y.sum()
    return float(np.abs(y - p).sum() / total) if total > 0 else float("nan")


def volume_buckets(fit: pd.DataFrame, zone_col: str = "pu_location_id", y_col: str = "trip_count") -> dict:
    """zone -> bucket by mean hourly demand in the fit period only (no test data used)."""
    means = fit.groupby(zone_col)[y_col].mean().sort_values(ascending=False)
    n = len(means)
    n_busy = max(1, round(n * BUSY_SHARE))
    n_mid = max(1, round(n * MID_SHARE))
    out = {}
    for i, zone in enumerate(means.index):
        out[int(zone)] = "busy" if i < n_busy else ("mid" if i < n_busy + n_mid else "quiet")
    return out


def evaluate(
    df: pd.DataFrame, pred_col: str, y_col: str = "trip_count", bucket_col: str = "bucket"
) -> list[dict]:
    """Metrics overall and per bucket: one dict per group."""
    rows = []
    groups = [("all", df)] + [(b, df[df[bucket_col] == b]) for b in BUCKETS]
    for name, g in groups:
        if g.empty:
            continue
        rows.append({
            "bucket": name, "rows": int(len(g)), "actual_trips": float(g[y_col].sum()),
            "mae": mae(g[y_col], g[pred_col]), "rmse": rmse(g[y_col], g[pred_col]),
            "wape": wape(g[y_col], g[pred_col]),
        })
    return rows
