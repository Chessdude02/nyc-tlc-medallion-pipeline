"""LightGBM training (Phase 4, D-37). Uses the native Booster so MLflow stores the model
without pickle.

The model is a correction on top of a baseline: it learns  trip_count - base_slot_mean  and a
forecast is  max(0, base_slot_mean + model output).  Always predict through `predict()`.
"""

from __future__ import annotations

import lightgbm as lgb
import numpy as np
import pandas as pd

from nyc_taxi.features.build import BASE, CATEGORICAL, FEATURES, TARGET

BASE_PARAMS = {
    "learning_rate": 0.05,
    "min_data_in_leaf": 50,
    "feature_fraction": 0.9,
    "bagging_fraction": 0.8,
    "bagging_freq": 1,
    "seed": 42,
    "deterministic": True,
    "num_threads": 4,
    "verbosity": -1,
}
# Small, fixed search, chosen on validation WAPE. L1 matches WAPE (sum of absolute errors).
CANDIDATES = [
    {"objective": "regression_l1", "num_leaves": 31},
    {"objective": "regression_l1", "num_leaves": 63},
    {"objective": "huber", "num_leaves": 31},
    {"objective": "regression", "num_leaves": 31},
]
MAX_ROUNDS = 2000
EARLY_STOP = 50


def to_xy(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.Series]:
    """Model inputs and the training target (the correction to the base)."""
    x = df[FEATURES].copy()
    x["pu_location_id"] = x["pu_location_id"].astype("int32")
    for c in FEATURES:
        if c != "pu_location_id":
            x[c] = x[c].astype("float64")
    return x, (df[TARGET] - df[BASE]).astype("float64")


def fit(train: pd.DataFrame, params: dict, rounds: int, val: pd.DataFrame | None = None) -> lgb.Booster:
    xt, yt = to_xy(train)
    dtrain = lgb.Dataset(xt, yt, categorical_feature=CATEGORICAL, free_raw_data=False)
    kwargs = {}
    if val is not None:
        xv, yv = to_xy(val)
        dval = lgb.Dataset(xv, yv, categorical_feature=CATEGORICAL, reference=dtrain)
        kwargs = {"valid_sets": [dval], "callbacks": [lgb.early_stopping(EARLY_STOP, verbose=False)]}
    return lgb.train({**BASE_PARAMS, **params, "metric": "l1"}, dtrain, num_boost_round=rounds, **kwargs)


def predict(model: lgb.Booster, df: pd.DataFrame) -> np.ndarray:
    """Forecast trips: base + learned correction, never below 0."""
    x, _ = to_xy(df)
    correction = model.predict(x, num_iteration=model.best_iteration or None)
    return np.clip(df[BASE].to_numpy(dtype=float) + correction, 0, None)
