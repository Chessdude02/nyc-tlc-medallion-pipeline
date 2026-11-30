"""Phase 4 job task 1: build ml.zone_hour_features from gold.zone_hour_demand (D-33, D-34).

Usage: build_features.py --src-root <bundle files>/src --catalog nyc_taxi
"""

import argparse
import json
import sys
from datetime import datetime, time


def main(argv: list[str] | None = None) -> dict:
    parser = argparse.ArgumentParser()
    parser.add_argument("--src-root", required=True)
    parser.add_argument("--catalog", required=True)
    args = parser.parse_args(argv)
    if args.src_root not in sys.path:
        sys.path.insert(0, args.src_root)

    from pyspark.sql import SparkSession

    from nyc_taxi import config
    from nyc_taxi.features.build import add_features, dense_demand
    from nyc_taxi.features.calendar import holidays_between, nonexistent_local_hours

    spark = SparkSession.builder.getOrCreate()
    n = config.Names(catalog=args.catalog)
    gold = spark.table(n.table(config.SCHEMA_GOLD, config.TABLE_ZONE_HOUR_DEMAND))

    # Range: first to last hour of the months present in silver (whole days, local time).
    silver = n.table(config.SCHEMA_SILVER, config.TABLE_SILVER_TRIPS)
    r = spark.sql(f"SELECT min(pickup_date) a, max(pickup_date) b FROM {silver}").first()

    start, end = datetime.combine(r.a, time(0)), datetime.combine(r.b, time(23))
    zones = sorted(int(x.pu_location_id) for x in gold.select("pu_location_id").distinct().collect())
    gap = nonexistent_local_hours(start, end, config.LOCAL_TZ)
    holidays = holidays_between(r.a, r.b)

    features = add_features(dense_demand(gold, zones, start, end, gap), holidays)
    table = n.table(config.SCHEMA_ML, config.TABLE_FEATURES)
    # CTAS with the timestampNtz table feature (pickup_hour is TIMESTAMP_NTZ; see D-31).
    features.createOrReplaceTempView("_features")
    spark.sql(
        f"CREATE OR REPLACE TABLE {table} "
        f"TBLPROPERTIES ('delta.feature.timestampNtz' = 'supported') AS SELECT * FROM _features"
    )

    stats = spark.sql(
        f"SELECT count(*) n, sum(trip_count) t, sum(int(trip_count = 0)) z FROM {table}"
    ).first()
    out = {
        "table": table, "start": str(start), "end": str(end), "zones": len(zones),
        "skipped_nonexistent_hours": [str(h) for h in gap], "holidays": [str(d) for d in holidays],
        "rows": stats.n, "trips": stats.t, "zero_rows": stats.z,
    }
    print(json.dumps(out, indent=2))
    return out


if __name__ == "__main__":
    main()
