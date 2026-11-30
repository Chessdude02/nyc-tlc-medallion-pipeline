"""Phase 3 pipeline report job (D-30). Runs as a serverless Python task after a pipeline update.

Counts every layer, breaks quarantine down by reason, counts warn-rule violations in silver,
reads the latest update's duration from the pipeline event log, runs nyc_taxi.pipeline_checks,
appends one row to <catalog>.raw.pipeline_run_report, prints JSON, and fails if a check fails.

Usage (set by resources/pipeline_report_job.yml):
    pipeline_report.py --src-root <bundle files>/src --catalog nyc_taxi --pipeline-id <id>
"""

import argparse
import json
import sys
from datetime import UTC, datetime


def main(argv: list[str] | None = None) -> dict:
    parser = argparse.ArgumentParser()
    parser.add_argument("--src-root", required=True)
    parser.add_argument("--catalog", required=True)
    parser.add_argument("--pipeline-id", required=True)
    args = parser.parse_args(argv)
    if args.src_root not in sys.path:
        sys.path.insert(0, args.src_root)

    from pyspark.sql import SparkSession

    from nyc_taxi import config
    from nyc_taxi.pipeline_checks import check_run
    from nyc_taxi.transforms.trips import WARN_RULES

    spark = SparkSession.builder.getOrCreate()
    n = config.Names(catalog=args.catalog)
    t = {
        "bronze": n.table(config.SCHEMA_BRONZE, config.TABLE_BRONZE_TRIPS),
        "silver": n.table(config.SCHEMA_SILVER, config.TABLE_SILVER_TRIPS),
        "quarantine": n.table(config.SCHEMA_SILVER, config.TABLE_QUARANTINE),
        "zones": n.table(config.SCHEMA_SILVER, config.TABLE_ZONES),
        "zone_hour_demand": n.table(config.SCHEMA_GOLD, config.TABLE_ZONE_HOUR_DEMAND),
        "daily_borough_summary": n.table(config.SCHEMA_GOLD, config.TABLE_DAILY_BOROUGH),
        "landing_inventory": n.table(config.SCHEMA_RAW, config.TABLE_LANDING_INVENTORY),
    }
    q = lambda sql: spark.sql(sql).collect()  # noqa: E731

    missing = [v for v in t.values() if not spark.catalog.tableExists(v)]
    if missing:
        raise SystemExit(
            "These tables do not exist yet: " + ", ".join(missing) + ". Run the pipeline update first: "
            "`databricks bundle run nyc_taxi_etl` (a --validate-only run creates no tables)."
        )

    report: dict = {"report_run_utc": datetime.now(UTC).isoformat(), "pipeline_id": args.pipeline_id}
    report["rows"] = {
        k: q(f"SELECT count(*) c FROM {v}")[0].c for k, v in t.items() if k != "landing_inventory"
    }

    bronze_by_month = {
        r.m: r.c
        for r in q(
            f"SELECT regexp_extract(_source_file, '([0-9]{{4}}-[0-9]{{2}})[.]parquet$', 1) m, count(*) c "
            f"FROM {t['bronze']} GROUP BY 1"
        )
    }
    landed_by_month = {
        r.month: r.rows
        for r in q(
            f"SELECT month, rows FROM {t['landing_inventory']} "
            f"WHERE folder = '{config.FOLDER_LANDING_YELLOW}'"
        )
    }
    report["bronze_by_month"] = dict(sorted(bronze_by_month.items()))
    report["landed_by_month"] = dict(sorted(landed_by_month.items()))
    report["quarantine_by_primary_reason"] = {
        r.primary_reason: r.c
        for r in q(f"SELECT primary_reason, count(*) c FROM {t['quarantine']} GROUP BY 1 ORDER BY 2 DESC")
    }
    report["quarantine_by_any_reason"] = {
        r.r: r.c
        for r in q(
            f"SELECT r, count(*) c FROM {t['quarantine']} LATERAL VIEW explode(quarantine_reasons) x AS r "
            "GROUP BY r ORDER BY 2 DESC"
        )
    }
    report["silver_warn_violations"] = {
        name: q(f"SELECT count(*) c FROM {t['silver']} WHERE NOT coalesce({rule}, false)")[0].c
        for name, rule in WARN_RULES.items()
    }
    trips_by_hour = {
        r.h: r.c for r in q(f"SELECT hour(pickup_ts) h, count(*) c FROM {t['silver']} GROUP BY 1")
    }
    report["silver_pickup_ts_type"] = dict(spark.table(t["silver"]).dtypes)["pickup_ts"]
    report["quietest_hour"] = min(trips_by_hour, key=trips_by_hour.get) if trips_by_hour else None
    report["busiest_hour"] = max(trips_by_hour, key=trips_by_hour.get) if trips_by_hour else None

    # Latest update duration from the event log (best effort: report the error instead of failing).
    try:
        r = q(
            "SELECT origin.update_id u, min(timestamp) s, max(timestamp) e "
            f"FROM event_log('{args.pipeline_id}') WHERE origin.update_id IS NOT NULL "
            "GROUP BY 1 ORDER BY s DESC LIMIT 1"
        )[0]
        report["latest_update"] = {
            "update_id": r.u,
            "start": str(r.s),
            "end": str(r.e),
            "duration_s": round((r.e - r.s).total_seconds(), 1),
        }
    except Exception as e:  # noqa: BLE001
        report["latest_update"] = {"error": f"{type(e).__name__}: {str(e)[:300]}"}

    zh = q(f"SELECT count(*) n, count(borough) b, sum(trip_count) s FROM {t['zone_hour_demand']}")[0]
    days = q(f"SELECT count(DISTINCT pickup_date) d FROM {t['silver']}")[0].d
    report["gold_checks"] = {
        "zone_hour_rows": zh.n,
        "zone_hour_rows_with_borough": zh.b,
        "zone_hour_trip_sum": zh.s,
        "daily_borough_rows": report["rows"]["daily_borough_summary"],
        "days_with_trips": days,
    }
    problems = check_run(
        bronze_by_month,
        landed_by_month,
        report["rows"]["silver"],
        report["rows"]["quarantine"],
        trips_by_hour,
        zh.n,
        zh.b,
        report["rows"]["daily_borough_summary"],
        days,
        zh.s,
    )
    report["problems"] = problems
    report["ok"] = not problems

    row = [
        (
            datetime.now(UTC),
            args.pipeline_id,
            report["ok"],
            report["rows"]["bronze"],
            report["rows"]["silver"],
            report["rows"]["quarantine"],
            json.dumps(report, default=str),
        )
    ]
    schema = (
        "report_run_utc timestamp, pipeline_id string, ok boolean, bronze_rows bigint, silver_rows bigint, "
        "quarantine_rows bigint, report_json string"
    )
    spark.createDataFrame(row, schema).write.mode("append").saveAsTable(
        n.table(config.SCHEMA_RAW, config.TABLE_PIPELINE_REPORT)
    )

    print(json.dumps(report, indent=2, default=str))
    if problems:
        raise SystemExit("pipeline report found problems: see JSON above")
    return report


if __name__ == "__main__":
    main()
