"""MLflow "model from code": historical-mean baseline (zone x weekday x hour) that returns trips (D-40).

Self-contained (pandas, mlflow only). Artifacts: slot_means and zone_means (Parquet), fitted on
the fit period. Same fallback as nyc_taxi.training.baselines.historical_mean: slot -> zone -> 0.
"""

import mlflow
import pandas as pd
from mlflow.pyfunc import PythonModel

KEYS = ["pu_location_id", "day_of_week", "hour_of_day"]


class HistoricalMeanForecaster(PythonModel):
    def load_context(self, context):
        self.slots = pd.read_parquet(context.artifacts["slot_means"])
        self.zones = pd.read_parquet(context.artifacts["zone_means"])

    def predict(self, context, model_input, params=None):
        x = model_input[KEYS].astype("int64").reset_index(drop=True)
        out = x.merge(self.slots, on=KEYS, how="left").merge(self.zones, on="pu_location_id", how="left")
        return out["slot_mean"].fillna(out["zone_mean"]).fillna(0.0).to_numpy(dtype=float)


mlflow.models.set_model(HistoricalMeanForecaster())
