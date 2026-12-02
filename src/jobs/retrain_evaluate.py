"""Phase 5 replay task 6: retrain, compare on the newly landed month, promote or not (D-42, D-43).

1. Backtest: train LightGBM and refit the historical mean on all months BEFORE the new month;
   forecast the new month; also score the currently deployed champion on it.
2. Decision (D-43 + D-46): LightGBM is promoted only if it beats the refreshed historical mean by
   >= MIN_WAPE_GAIN overall (busy at most MAX_BUSY_REGRESSION worse) AND is at least as good as the
   deployed champion overall and in busy zones. Otherwise the deployed champion is kept if it is at
   least as good as the refreshed mean; else the refreshed mean becomes champion.
3. Register: LightGBM refit on all months is always registered (`challenger`, or `champion` if
   promoted); a refreshed historical-mean version is registered only when it becomes champion.

Usage: retrain_evaluate.py --src-root <bundle files>/src --catalog nyc_taxi
"""

import argparse
import calendar
import json
import sys
from datetime import UTC, date, datetime, timedelta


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
    from nyc_taxi.registry import forecasters
    from nyc_taxi.replay import LANDING
    from nyc_taxi.training import metrics, model, workflow
    from nyc_taxi.training.gate import BASELINE, PROMOTE, champion_decision

    spark = SparkSession.builder.getOrCreate()
    n = config.Names(catalog=args.catalog)
    started = datetime.now(UTC)
    open_rows = spark.sql(
        f"SELECT month FROM {n.table(config.SCHEMA_ML, config.TABLE_REPLAY_LOG)} WHERE status = '{LANDING}'"
    ).collect()
    if len(open_rows) != 1:
        raise SystemExit(f"expected exactly one month in status '{LANDING}', found {len(open_rows)}")
    month = open_rows[0].month
    y, m = (int(x) for x in month.split("-"))
    eval_start, eval_end = date(y, m, 1), date(y, m, calendar.monthrange(y, m)[1])

    df = spark.table(n.table(config.SCHEMA_ML, config.TABLE_FEATURES)).toPandas()
    df.attrs = {}  # Spark Connect metadata breaks pandas.to_parquet (Phase 4)
    df["pickup_date"] = df["pickup_date"].astype("datetime64[ns]").dt.date
    if df["pickup_date"].max() < eval_end:
        raise SystemExit(
            f"feature table ends {df['pickup_date'].max()}, before {eval_end}; pipeline/features stale?"
        )

    name = n.table(config.SCHEMA_ML, config.REGISTERED_MODEL)
    client = MlflowClient(registry_uri="databricks-uc")
    user = spark.sql("SELECT current_user() u").first().u
    mlflow.set_tracking_uri("databricks")
    mlflow.set_registry_uri("databricks-uc")
    mlflow.set_experiment(f"/Users/{user}/{config.EXPERIMENT_NAME}")

    results: dict = {"eval_month": month}
    with mlflow.start_run(run_name=f"retrain_{month}_{started:%Y%m%dT%H%M%SZ}") as parent:

        def log_candidate(cand, v_wape, best_iteration):
            with mlflow.start_run(run_name=f"cand_{cand['objective']}_{cand['num_leaves']}", nested=True):
                mlflow.log_params(cand)
                mlflow.log_metrics({"val_wape": v_wape, "best_iteration": best_iteration})

        bt = workflow.backtest_month(df, eval_start, eval_end, log_candidate)
        ev = bt["eval"]
        results["split"] = bt["split"].as_dict()
        results["chosen"] = {
            **bt["chosen"]["params"],
            "rounds": bt["chosen"]["rounds"],
            "val_wape": bt["chosen"]["val_wape"],
        }

        # Currently deployed champion, as it is (trained on older data)
        champ = client.get_model_version_by_alias(name, config.ALIAS_CHAMPION)
        champ_model = mlflow.pyfunc.load_model(f"models:/{name}@{config.ALIAS_CHAMPION}")
        ev["pred_champion_deployed"] = champ_model.predict(forecasters.model_input(ev))
        results["champion_before"] = {
            "version": str(champ.version),
            "model_type": champ.tags.get("model_type"),
        }

        eval_rows = []
        for mdl in ("lightgbm", "historical_mean", "seasonal_naive", "champion_deployed"):
            for r in metrics.evaluate(ev, f"pred_{mdl}"):
                eval_rows.append({"model": mdl, **r})
                mlflow.log_metrics({f"eval_{mdl}_{r['bucket']}_{k}": r[k] for k in ("mae", "rmse", "wape")})
        results["eval"] = eval_rows
        w = {
            mdl: workflow.wape_by_bucket([r for r in eval_rows if r["model"] == mdl])
            for mdl in ("lightgbm", "historical_mean", "champion_deployed")
        }
        gate = champion_decision(
            w["lightgbm"],
            w["historical_mean"],
            w["champion_deployed"],
            config.MIN_WAPE_GAIN,
            config.MAX_BUSY_REGRESSION,
        )
        results["gate"] = gate
        mlflow.log_dict(
            {"gate": gate, "chosen": results["chosen"], "bucket_map": bt["bucket_map"]}, "gate.json"
        )

        # Refit on all months up to and including the new one, then register (D-43)
        first = df["pickup_date"].min() + timedelta(days=7)
        full = workflow.between(df, first, eval_end)
        booster = model.fit(full, bt["chosen"]["params"], bt["chosen"]["rounds"])
        info = forecasters.log_lgbm(booster, ev.head(5), registered_model_name=name)
        lgbm_v = str(info.registered_model_version)
        client.set_model_version_tag(name, lgbm_v, "model_type", "lightgbm_correction")
        client.set_model_version_tag(name, lgbm_v, "trained_through", str(eval_end))
        client.set_model_version_tag(name, lgbm_v, f"eval_wape_{month}", f"{w['lightgbm']['all']:.4f}")
        registered = {"lightgbm_version": lgbm_v, "action": gate["action"]}
        if gate["action"] == PROMOTE:
            client.set_registered_model_alias(name, config.ALIAS_CHAMPION, lgbm_v)
            registered["champion"] = lgbm_v
        else:
            client.set_registered_model_alias(name, config.ALIAS_CHALLENGER, lgbm_v)
            registered["challenger"] = lgbm_v
            if gate["action"] == BASELINE:
                with mlflow.start_run(run_name=f"historical_mean_{month}", nested=True):
                    b_info = forecasters.log_historical_mean(full, ev.head(5), registered_model_name=name)
                hm_v = str(b_info.registered_model_version)
                client.set_model_version_tag(name, hm_v, "model_type", "historical_mean")
                client.set_model_version_tag(name, hm_v, "trained_through", str(eval_end))
                client.set_model_version_tag(
                    name, hm_v, f"eval_wape_{month}", f"{w['historical_mean']['all']:.4f}"
                )
                client.set_registered_model_alias(name, config.ALIAS_CHAMPION, hm_v)
                registered["champion"] = hm_v
            else:  # keep: the champion alias stays on the deployed version (D-46)
                registered["champion"] = str(champ.version)
        results["registered"] = registered
        results["mlflow_run_id"] = parent.info.run_id

    rows = [
        (
            started,
            results["mlflow_run_id"],
            registered["champion"],
            r["model"],
            f"eval_{month}",
            r["bucket"],
            r["rows"],
            r["actual_trips"],
            r["mae"],
            r["rmse"],
            r["wape"],
        )
        for r in eval_rows
    ]
    schema = (
        "run_utc timestamp, mlflow_run_id string, model_version string, model string, split string, "
        "bucket string, rows bigint, actual_trips double, mae double, rmse double, wape double"
    )
    spark.createDataFrame(rows, schema).write.mode("append").saveAsTable(
        n.table(config.SCHEMA_ML, config.TABLE_MODEL_EVALUATION)
    )
    results["runtime_s"] = round((datetime.now(UTC) - started).total_seconds(), 1)
    print(json.dumps(results, indent=2, default=str))
    return results


if __name__ == "__main__":
    main()
