"""Log the two forecasters with identical inputs/outputs so they can share one registered model
and swap the `champion` / `challenger` aliases (D-40)."""

from __future__ import annotations

import json
import tempfile
from pathlib import Path

import pandas as pd

from nyc_taxi.features.build import BASE, FEATURES

HERE = Path(__file__).resolve().parent
MODEL_INPUT_COLUMNS = [*FEATURES, BASE]


def _plain(df: pd.DataFrame) -> pd.DataFrame:
    """Copy without `df.attrs`. On Databricks, Spark Connect's toPandas() puts non-JSON objects
    (PlanMetrics) in attrs, and pandas.to_parquet fails trying to save them (run 813100681746649)."""
    out = df.copy()
    out.attrs = {}
    return out


def model_input(df: pd.DataFrame) -> pd.DataFrame:
    x = _plain(df)[MODEL_INPUT_COLUMNS].copy()
    for c in MODEL_INPUT_COLUMNS:
        x[c] = x[c].astype("int32") if c == "pu_location_id" else x[c].astype("float64")
    return x


def _signature(example: pd.DataFrame):
    import numpy as np
    from mlflow.models import infer_signature

    return infer_signature(example, np.zeros(len(example), dtype=float))


def log_lgbm(booster, example: pd.DataFrame, registered_model_name: str | None = None):
    import mlflow

    with tempfile.TemporaryDirectory() as d:
        booster_path, meta_path = Path(d, "booster.txt"), Path(d, "meta.json")
        booster.save_model(str(booster_path))
        meta_path.write_text(json.dumps({"features": FEATURES, "base_column": BASE}), encoding="utf-8")
        x = model_input(example)
        return mlflow.pyfunc.log_model(
            name="model",
            python_model=str(HERE / "lgbm_forecaster.py"),
            artifacts={"booster": str(booster_path), "meta": str(meta_path)},
            signature=_signature(x),
            input_example=x,
            registered_model_name=registered_model_name,
            pip_requirements=["lightgbm==4.6.0", "pandas", "numpy"],
        )


def log_historical_mean(fit: pd.DataFrame, example: pd.DataFrame, registered_model_name: str | None = None):
    import mlflow

    keys = ["pu_location_id", "day_of_week", "hour_of_day"]
    fit = _plain(fit)
    slots = fit.groupby(keys)["trip_count"].mean().rename("slot_mean").reset_index()
    zones = fit.groupby("pu_location_id")["trip_count"].mean().rename("zone_mean").reset_index()
    slots[keys] = slots[keys].astype("int64")
    zones["pu_location_id"] = zones["pu_location_id"].astype("int64")
    with tempfile.TemporaryDirectory() as d:
        sp, zp = Path(d, "slot_means.parquet"), Path(d, "zone_means.parquet")
        slots.to_parquet(sp, index=False)
        zones.to_parquet(zp, index=False)
        x = model_input(example)
        return mlflow.pyfunc.log_model(
            name="model",
            python_model=str(HERE / "historical_mean_forecaster.py"),
            artifacts={"slot_means": str(sp), "zone_means": str(zp)},
            signature=_signature(x),
            input_example=x,
            registered_model_name=registered_model_name,
            pip_requirements=["pandas", "pyarrow", "numpy"],
        )
