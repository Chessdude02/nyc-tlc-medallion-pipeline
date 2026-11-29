"""Phase 1 smoke test, run as a serverless Python task (decision D-19).

Proves on Databricks that:
1. job tasks can import the `nyc_taxi` package from the bundle's synced files, and
2. the catalog, schemas and Volume declared in `resources/uc.yml` exist.

Usage (set by resources/smoke_job.yml):
    smoke_import.py --src-root <bundle files>/src --catalog nyc_taxi
"""

import argparse
import json
import os
import sys


def main(argv: list[str] | None = None) -> dict:
    parser = argparse.ArgumentParser()
    parser.add_argument("--src-root", required=True)
    parser.add_argument("--catalog", required=True)
    args = parser.parse_args(argv)

    # Jobs on serverless have no fixed working directory, so add the package root explicitly.
    if args.src_root not in sys.path:
        sys.path.insert(0, args.src_root)

    from nyc_taxi.config import ALL_SCHEMAS, Names

    names = Names(catalog=args.catalog)
    result: dict = {"src_root": args.src_root, "import_nyc_taxi": "PASS", "checks": []}

    from pyspark.sql import SparkSession

    spark = SparkSession.builder.getOrCreate()
    existing = {r[0] for r in spark.sql(f"SHOW SCHEMAS IN {names.catalog}").collect()}
    for schema in ALL_SCHEMAS:
        result["checks"].append({"schema": names.schema(schema), "exists": schema in existing})

    try:
        entries = os.listdir(names.volume_root)  # POSIX access to Volumes worked in Phase 0
        result["volume"] = {"path": names.volume_root, "exists": True, "entries": len(entries)}
    except Exception as e:  # report, do not hide
        result["volume"] = {"path": names.volume_root, "exists": False, "error": f"{type(e).__name__}: {e}"}

    ok = all(c["exists"] for c in result["checks"]) and result["volume"]["exists"]
    result["status"] = "PASS" if ok else "FAIL"
    print(json.dumps(result, indent=2))
    if not ok:
        raise SystemExit("smoke test failed: see JSON above")
    return result


if __name__ == "__main__":
    main()
