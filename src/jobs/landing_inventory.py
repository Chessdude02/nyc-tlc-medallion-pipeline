"""Phase 2 landing inventory job (D-25). Runs as a serverless Python task.

For every Parquet file in landing/yellow and replay/yellow of the raw Volume it records:
size, SHA-256, row count from the Parquet footer, and the column list. It compares size and
SHA-256 with manifest/manifest.csv (written by scripts/download_tlc.ps1 on the owner's PC),
checks that no month sits in both folders, prints a JSON report, and overwrites the table
<catalog>.raw.landing_inventory. Fails if any check fails.

Usage (set by resources/landing_inventory_job.yml):
    landing_inventory.py --src-root <bundle files>/src --catalog nyc_taxi
"""

import argparse
import json
import os
import sys
from datetime import UTC, datetime


def main(argv: list[str] | None = None) -> dict:
    parser = argparse.ArgumentParser()
    parser.add_argument("--src-root", required=True)
    parser.add_argument("--catalog", required=True)
    args = parser.parse_args(argv)
    if args.src_root not in sys.path:
        sys.path.insert(0, args.src_root)

    from nyc_taxi import config
    from nyc_taxi.landing import build_report, collect_file_facts, parse_manifest_csv

    names = config.Names(catalog=args.catalog)
    started = datetime.now(UTC)

    facts = collect_file_facts(names.volume_root, (config.FOLDER_LANDING_YELLOW, config.FOLDER_REPLAY_YELLOW))

    manifest_path = names.volume_path(f"{config.FOLDER_MANIFEST}/{config.MANIFEST_FILE}")
    manifest = []
    if os.path.exists(manifest_path):
        with open(manifest_path, encoding="utf-8") as f:
            manifest = parse_manifest_csv(f.read())

    report = build_report(facts, manifest)
    if not manifest:
        report["problems"].append(f"manifest not found or empty: {manifest_path}")
        report["ok"] = False

    zone_path = names.volume_path(f"{config.FOLDER_REFERENCE}/{config.ZONE_LOOKUP_FILE}")
    if os.path.exists(zone_path):
        with open(zone_path, encoding="utf-8") as f:
            lines = [ln for ln in f.read().splitlines() if ln.strip()]
        report["zone_lookup"] = {
            "path": zone_path,
            "bytes": os.path.getsize(zone_path),
            "data_rows": len(lines) - 1,
        }
    else:
        report["zone_lookup"] = {"path": zone_path, "missing": True}
        report["problems"].append(f"zone lookup missing: {zone_path}")
        report["ok"] = False

    report["run_started_utc"] = started.isoformat()
    report["runtime_s"] = round((datetime.now(UTC) - started).total_seconds(), 1)

    # Persist one row per file so later phases (and the README) can cite the counts.
    from pyspark.sql import SparkSession
    from pyspark.sql import types as T

    spark = SparkSession.builder.getOrCreate()
    schema = T.StructType(
        [
            T.StructField("inventory_run_utc", T.TimestampType()),
            T.StructField("folder", T.StringType()),
            T.StructField("file_name", T.StringType()),
            T.StructField("month", T.StringType()),
            T.StructField("bytes", T.LongType()),
            T.StructField("rows", T.LongType()),
            T.StructField("n_columns", T.IntegerType()),
            T.StructField("columns", T.StringType()),
            T.StructField("sha256", T.StringType()),
            T.StructField("size_match", T.BooleanType()),
            T.StructField("sha256_match", T.BooleanType()),
        ]
    )
    data = [
        (started, r["folder"], r["file_name"], r["month"], r["bytes"], r["rows"], r["n_columns"],
         ",".join(r["columns"]), r["sha256"], r["size_match"], r["sha256_match"])
        for r in report["files"]
    ]
    table = names.table(config.SCHEMA_RAW, config.TABLE_LANDING_INVENTORY)
    df = spark.createDataFrame(data, schema)
    df.write.mode("overwrite").option("overwriteSchema", "true").saveAsTable(table)
    report["table"] = table

    # Columns make the JSON long; the table keeps them.
    printable = {k: v for k, v in report.items() if k != "files"}
    printable["files"] = [
        {k: r[k] for k in ("folder", "month", "bytes", "rows", "n_columns", "size_match", "sha256_match")}
        for r in report["files"]
    ]
    print(json.dumps(printable, indent=2, default=str))
    if not report["ok"]:
        raise SystemExit("landing inventory found problems: see JSON above")
    return report


if __name__ == "__main__":
    main()
