"""MLflow "model from code": LightGBM correction model that returns trips (D-37, D-40).

Self-contained on purpose (only lightgbm, numpy, pandas, mlflow): MLflow stores this file with
the model and runs it at load time, so it must not import the nyc_taxi package.
Artifacts: booster (native LightGBM text file), meta (JSON with feature list and base column).
"""

import json

import lightgbm as lgb
import mlflow
import numpy as np
from mlflow.pyfunc import PythonModel


class LgbmForecaster(PythonModel):
    def load_context(self, context):
        self.booster = lgb.Booster(model_file=context.artifacts["booster"])
        with open(context.artifacts["meta"], encoding="utf-8") as f:
            meta = json.load(f)
        self.features = meta["features"]
        self.base = meta["base_column"]

    def predict(self, context, model_input, params=None):
        x = model_input[self.features].copy()
        for c in self.features:
            x[c] = x[c].astype("int32") if c == "pu_location_id" else x[c].astype("float64")
        correction = self.booster.predict(x)
        return np.clip(model_input[self.base].to_numpy(dtype=float) + correction, 0, None)


mlflow.models.set_model(LgbmForecaster())
