"""Phase 5 replay task 7: forecast the next 7 days with the champion -> gold.demand_predictions (D-44).

The forecast covers the 168 hours after the last landed day. Rows for the same forecast_origin are
replaced, so a retry does not duplicate them. Marks the month `completed` in ml.replay_log.

Usage: batch_score.py --src-root <bundle files>/src --catalog nyc_taxi
"""

import argparse
import json
import sys
from datetime import UTC, datetime, time, timedelta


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
    from pyspark.sql import functions as F

    from nyc_taxi import config
    from nyc_taxi.features.build import add_features, dense_demand, with_future_hours
    from nyc_taxi.features.calendar import holidays_between, nonexistent_local_hours
    from nyc_taxi.registry import forecasters
    from nyc_taxi.replay import COMPLETED, LANDING

    spark = SparkSession.builder.getOrCreate()
    n = config.Names(catalog=args.catalog)
    started = datetime.now(UTC)
    mlflow.set_registry_uri("databricks-uc")
    name = n.table(config.SCHEMA_ML, config.REGISTERED_MODEL)
    champ = MlflowClient(registry_uri="databricks-uc").get_model_version_by_alias(name, config.ALIAS_CHAMPION)

    silver = n.table(config.SCHEMA_SILVER, config.TABLE_SILVER_TRIPS)
    r = spark.sql(f"SELECT min(pickup_date) a, max(pickup_date) b FROM {silver}").first()
    hist_start, hist_end = datetime.combine(r.a, time(0)), datetime.combine(r.b, time(23))
    fut_start, fut_end = hist_end + timedelta(hours=1), hist_end + timedelta(hours=config.HORIZON_HOURS)

    gold = spark.table(n.table(config.SCHEMA_GOLD, config.TABLE_ZONE_HOUR_DEMAND))
    zones = sorted(int(x.pu_location_id) for x in gold.select("pu_location_id").distinct().collect())
    dense = dense_demand(
        gold, zones, hist_start, hist_end, nonexistent_local_hours(hist_start, hist_end, config.LOCAL_TZ)
    )
    full = with_future_hours(
        dense, zones, fut_start, fut_end, nonexistent_local_hours(fut_start, fut_end, config.LOCAL_TZ)
    )
    feats = add_features(full, holidays_between(r.a, fut_end.date()))
    future = feats.filter(F.col("pickup_hour") >= F.lit(fut_start).cast("timestamp_ntz")).toPandas()
    future.attrs = {}

    champion = mlflow.pyfunc.load_model(f"models:/{name}@{config.ALIAS_CHAMPION}")
    future["predicted_trips"] = champion.predict(forecasters.model_input(future))

    table = n.table(config.SCHEMA_GOLD, config.TABLE_PREDICTIONS)
    spark.sql(
        f"CREATE TABLE IF NOT EXISTS {table} (forecast_origin TIMESTAMP_NTZ, pickup_hour TIMESTAMP_NTZ, "
        "pu_location_id INT, predicted_trips DOUBLE, model_version STRING, model_type STRING, "
        "scored_at TIMESTAMP) "
        "TBLPROPERTIES ('delta.feature.timestampNtz' = 'supported')"
    )
    spark.sql(f"DELETE FROM {table} WHERE forecast_origin = TIMESTAMP_NTZ'{fut_start:%Y-%m-%d %H:%M:%S}'")
    out_rows = [
        (
            fut_start,
            ph.to_pydatetime(),
            int(z),
            float(p),
            str(champ.version),
            champ.tags.get("model_type"),
            started,
        )
        for ph, z, p in zip(
            future["pickup_hour"], future["pu_location_id"], future["predicted_trips"], strict=True
        )
    ]
    schema = (
        "forecast_origin timestamp_ntz, pickup_hour timestamp_ntz, pu_location_id int, "
        "predicted_trips double, "
        "model_version string, model_type string, scored_at timestamp"
    )
    spark.createDataFrame(out_rows, schema).write.mode("append").saveAsTable(table)

    log_table = n.table(config.SCHEMA_ML, config.TABLE_REPLAY_LOG)
    spark.sql(
        f"UPDATE {log_table} SET status = '{COMPLETED}', completed_at = current_timestamp() "
        f"WHERE status = '{LANDING}'"
    )

    out = {
        "forecast_origin": str(fut_start),
        "forecast_end": str(fut_end),
        "rows": len(out_rows),
        "zones": len(zones),
        "predicted_trips_total": round(float(future["predicted_trips"].sum()), 1),
        "champion_version": str(champ.version),
        "champion_type": champ.tags.get("model_type"),
        "runtime_s": round((datetime.now(UTC) - started).total_seconds(), 1),
    }
    print(json.dumps(out, indent=2))
    return out


if __name__ == "__main__":
    main()
