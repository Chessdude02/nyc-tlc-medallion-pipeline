"""Both registered forecasters must reproduce the in-code predictions after an MLflow round trip."""

import numpy as np
import pandas as pd
import pytest

pytest.importorskip("mlflow")
pytest.importorskip("lightgbm")

from nyc_taxi.features.build import BASE, FEATURES  # noqa: E402
from nyc_taxi.registry import forecasters  # noqa: E402
from nyc_taxi.training import baselines, model  # noqa: E402


@pytest.fixture
def data():
    rng = np.random.default_rng(1)
    n = 2000
    df = pd.DataFrame({f: rng.random(n) for f in FEATURES})
    df["pu_location_id"] = rng.integers(1, 6, n)
    df["day_of_week"] = rng.integers(1, 8, n)
    df["hour_of_day"] = rng.integers(0, 24, n)
    df[BASE] = df["slot_mean_all_lag168"] * 10
    df["trip_count"] = np.round(df[BASE] + (df["hour_of_day"] > 16) * 3).clip(0)
    return df


def test_lgbm_roundtrip(tmp_path, data):
    import mlflow

    mlflow.set_tracking_uri(f"file:{tmp_path / 'mlruns'}")
    booster = model.fit(data.iloc[:1500], {"objective": "regression_l1", "num_leaves": 15}, 50)
    test = data.iloc[1500:]
    with mlflow.start_run():
        info = forecasters.log_lgbm(booster, test.head(5))
    loaded = mlflow.pyfunc.load_model(info.model_uri)
    got = loaded.predict(forecasters.model_input(test))
    assert np.allclose(got, model.predict(booster, test))


def test_historical_mean_roundtrip(tmp_path, data):
    import mlflow

    mlflow.set_tracking_uri(f"file:{tmp_path / 'mlruns'}")
    fit, test = data.iloc[:1500], data.iloc[1500:].copy()
    test.loc[test.index[0], "pu_location_id"] = 99  # unseen zone -> 0
    with mlflow.start_run():
        info = forecasters.log_historical_mean(fit, test.head(5))
    loaded = mlflow.pyfunc.load_model(info.model_uri)
    got = loaded.predict(forecasters.model_input(test))
    assert np.allclose(got, baselines.historical_mean(fit, test).to_numpy())
    assert got[0] == 0.0


def test_historical_mean_ignores_non_json_attrs(tmp_path, data):
    """Databricks toPandas() sets df.attrs to objects pandas cannot write to Parquet."""
    import mlflow

    class PlanMetrics:  # stand-in for the Spark Connect object
        pass

    mlflow.set_tracking_uri(f"file:{tmp_path / 'mlruns'}")
    fit = data.iloc[:1500].copy()
    fit.attrs = {"metrics": PlanMetrics()}
    with mlflow.start_run():
        info = forecasters.log_historical_mean(fit, data.iloc[1500:1505])
    assert info.model_uri
