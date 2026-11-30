"""Phase 4 job task 2: baselines + LightGBM, MLflow tracking, Unity Catalog registry (D-35 to D-40).

Reads ml.zone_hour_features, splits by time, picks the best candidate on validation WAPE,
refits on train+validation, evaluates everything once on test, logs to MLflow, and registers
the LightGBM forecaster in Unity Catalog. Aliases (D-38, D-40):
- gate passed  -> LightGBM version gets `champion`;
- gate failed  -> LightGBM version gets `challenger`; if the model has no `champion` yet, the
  historical-mean forecaster is registered as a version and gets `champion`.

Usage: train_model.py --src-root <bundle files>/src --catalog nyc_taxi
"""

import argparse
import json
import sys
from datetime import UTC, datetime


def main(argv: list[str] | None = None) -> dict:
    parser = argparse.ArgumentParser()
    parser.add_argument("--src-root", required=True)
    parser.add_argument("--catalog", required=True)
    args = parser.parse_args(argv)
    if args.src_root not in sys.path:
        sys.path.insert(0, args.src_root)

    import mlflow
    from mlflow import MlflowClient
    from pyspark.sql import SparkSession

    from nyc_taxi import config
    from nyc_taxi.features.build import FEATURES
    from nyc_taxi.registry import forecasters
    from nyc_taxi.training import baselines, metrics, model
    from nyc_taxi.training.splits import time_split

    spark = SparkSession.builder.getOrCreate()
    n = config.Names(catalog=args.catalog)
    started = datetime.now(UTC)
    df = spark.table(n.table(config.SCHEMA_ML, config.TABLE_FEATURES)).toPandas()
    df.attrs = {}  # Spark Connect metadata (PlanMetrics) is not JSON; it breaks pandas.to_parquet
    df["pickup_date"] = df["pickup_date"].astype("datetime64[ns]").dt.date

    split = time_split(df["pickup_date"].min(), df["pickup_date"].max())
    in_range = lambda a, b: df[(df["pickup_date"] >= a) & (df["pickup_date"] <= b)]  # noqa: E731
    train = in_range(split.train_start, split.train_end)
    val = in_range(split.val_start, split.val_end)
    test = in_range(split.test_start, split.test_end).copy()
    train_val = in_range(split.train_start, split.val_end)

    # Buckets from the training period only; test uses the same zone -> bucket map.
    bucket_map = metrics.volume_buckets(train)
    test["bucket"] = test["pu_location_id"].map(bucket_map).fillna("quiet")

    user = spark.sql("SELECT current_user() u").first().u
    mlflow.set_tracking_uri("databricks")
    mlflow.set_registry_uri("databricks-uc")
    mlflow.set_experiment(f"/Users/{user}/{config.EXPERIMENT_NAME}")

    results: dict = {
        "split": split.as_dict(),
        "rows": {"train": len(train), "val": len(val), "test": len(test)},
    }
    with mlflow.start_run(run_name=f"train_{started:%Y%m%dT%H%M%SZ}") as parent:
        mlflow.log_params({f"split_{k}": v for k, v in split.as_dict().items()})
        mlflow.log_params({"features": ",".join(FEATURES), "horizon_hours": config.HORIZON_HOURS})

        # 1) candidate search on validation
        best = None
        for cand in model.CANDIDATES:
            with mlflow.start_run(run_name=f"cand_{cand['objective']}_{cand['num_leaves']}", nested=True):
                b = model.fit(train, cand, model.MAX_ROUNDS, val)
                v_wape = metrics.wape(val["trip_count"], model.predict(b, val))
                mlflow.log_params(cand)
                mlflow.log_metrics({"val_wape": v_wape, "best_iteration": b.best_iteration})
                if best is None or v_wape < best[0]:
                    best = (v_wape, cand, b.best_iteration)
        val_wape, params, rounds = best
        results["chosen"] = {**params, "rounds": rounds, "val_wape": val_wape}

        # 2) refit on train+val with the chosen settings, evaluate once on test
        final = model.fit(train_val, params, rounds)
        test["pred_model"] = model.predict(final, test)
        test["pred_seasonal_naive"] = baselines.seasonal_naive(test)
        test["pred_historical_mean"] = baselines.historical_mean(train_val, test)

        eval_rows = []
        for name in ("model", "seasonal_naive", "historical_mean"):
            for r in metrics.evaluate(test, f"pred_{name}"):
                eval_rows.append({"model": name, **r})
                mlflow.log_metrics({f"test_{name}_{r['bucket']}_{m}": r[m] for m in ("mae", "rmse", "wape")})
        results["test"] = eval_rows

        # 3) gate (D-38): beat both baselines on overall test WAPE and in the busy bucket
        w = {(r["model"], r["bucket"]): r["wape"] for r in eval_rows}
        gate = {
            "beats_naive_all": w[("model", "all")] < w[("seasonal_naive", "all")],
            "beats_mean_all": w[("model", "all")] < w[("historical_mean", "all")],
            "beats_naive_busy": w[("model", "busy")] < w[("seasonal_naive", "busy")],
            "beats_mean_busy": w[("model", "busy")] < w[("historical_mean", "busy")],
        }
        gate["passed"] = all(gate.values())
        results["gate"] = gate
        summary = {"bucket_map": bucket_map, "gate": gate, "chosen": results["chosen"]}
        mlflow.log_dict(summary, "run_summary.json")

        # 4) register LightGBM in Unity Catalog; aliases per D-38 / D-40
        name = n.table(config.SCHEMA_ML, config.REGISTERED_MODEL)
        client = MlflowClient()
        info = forecasters.log_lgbm(final, test.head(5), registered_model_name=name)
        version = str(info.registered_model_version)
        client.set_model_version_tag(name, version, "model_type", "lightgbm_correction")
        client.set_model_version_tag(name, version, "test_wape_all", f"{w[('model', 'all')]:.4f}")
        registered = {"name": name, "lightgbm_version": version}
        if gate["passed"]:
            client.set_registered_model_alias(name, config.ALIAS_CHAMPION, version)
            registered["champion"] = version
        else:
            client.set_registered_model_alias(name, config.ALIAS_CHALLENGER, version)
            registered["challenger"] = version
            try:
                current = client.get_model_version_by_alias(name, config.ALIAS_CHAMPION)
                registered["champion"] = str(current.version)
                registered["champion_existing"] = True
            except Exception:  # noqa: BLE001  no champion yet -> the historical mean becomes champion
                with mlflow.start_run(run_name="historical_mean_champion", nested=True):
                    mlflow.log_metrics({f"test_{r['bucket']}_wape": r["wape"] for r in eval_rows
                                        if r["model"] == "historical_mean"})
                    b_info = forecasters.log_historical_mean(
                        train_val, test.head(5), registered_model_name=name
                    )
                b_version = str(b_info.registered_model_version)
                client.set_model_version_tag(name, b_version, "model_type", "historical_mean")
                b_wape = w[("historical_mean", "all")]
                client.set_model_version_tag(name, b_version, "test_wape_all", f"{b_wape:.4f}")
                client.set_registered_model_alias(name, config.ALIAS_CHAMPION, b_version)
                registered["champion"] = b_version
        results["registered"] = registered
        results["mlflow_run_id"] = parent.info.run_id

    # 5) evaluation table (append) for later phases and the README
    rows = [
        (started, results["mlflow_run_id"], version, r["model"], "test", r["bucket"], r["rows"],
         r["actual_trips"], r["mae"], r["rmse"], r["wape"])
        for r in eval_rows
    ]
    schema = ("run_utc timestamp, mlflow_run_id string, model_version string, model string, split string, "
              "bucket string, rows bigint, actual_trips double, mae double, rmse double, wape double")
    spark.createDataFrame(rows, schema).write.mode("append").saveAsTable(
        n.table(config.SCHEMA_ML, config.TABLE_MODEL_EVALUATION)
    )
    results["runtime_s"] = round((datetime.now(UTC) - started).total_seconds(), 1)
    print(json.dumps(results, indent=2, default=str))
    return results


if __name__ == "__main__":
    main()
