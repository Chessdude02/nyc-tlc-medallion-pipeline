"""Baselines the model must beat (Phase 4, D-36)."""

from __future__ import annotations

import pandas as pd


def seasonal_naive(df: pd.DataFrame) -> pd.Series:
    """Same zone, same hour, one week earlier (lag_168). Missing lag (DST gap) -> 0."""
    return df["lag_168"].fillna(0.0)


def historical_mean(fit: pd.DataFrame, df: pd.DataFrame) -> pd.Series:
    """Mean trips per (zone, day of week, hour of day) in the fit period; falls back to zone mean, then 0."""
    keys = ["pu_location_id", "day_of_week", "hour_of_day"]
    by_slot = fit.groupby(keys)["trip_count"].mean().rename("_slot")
    by_zone = fit.groupby("pu_location_id")["trip_count"].mean().rename("_zone")
    out = df[keys].join(by_slot, on=keys).join(by_zone, on="pu_location_id")
    return out["_slot"].fillna(out["_zone"]).fillna(0.0)
