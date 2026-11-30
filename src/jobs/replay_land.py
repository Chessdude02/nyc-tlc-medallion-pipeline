"""Phase 5 replay task 1: move the next held-back month from replay/ to landing/ (D-41).

Safe to run twice (serverless may retry tasks automatically): the month is logged in
ml.replay_log before the file moves, and an unfinished month is resumed, never skipped.

Usage: replay_land.py --src-root <bundle files>/src --catalog nyc_taxi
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
    if args.src_root not in sys.path:
        sys.path.insert(0, args.src_root)

    from pyspark.sql import SparkSession

    from nyc_taxi import config
    from nyc_taxi.landing import month_from_file_name
    from nyc_taxi.replay import LANDING, move_file, plan_landing

    spark = SparkSession.builder.getOrCreate()
    n = config.Names(catalog=args.catalog)
    log_table = n.table(config.SCHEMA_ML, config.TABLE_REPLAY_LOG)
    spark.sql(
        f"CREATE TABLE IF NOT EXISTS {log_table} (month STRING, status STRING, file_name STRING, "
        "landed_at TIMESTAMP, completed_at TIMESTAMP)"
    )
    log = [(r.month, r.status) for r in spark.table(log_table).collect()]

    replay_dir = n.volume_path(config.FOLDER_REPLAY_YELLOW)
    landing_dir = n.volume_path(config.FOLDER_LANDING_YELLOW)
    replay_months = (
        sorted(m for m in (month_from_file_name(f) for f in os.listdir(replay_dir)) if m)
        if os.path.isdir(replay_dir)
        else []
    )

    plan = plan_landing(replay_months, log)
    out = {"plan": plan, "replay_months_before": replay_months}
    if plan["action"] == "done":
        print(json.dumps(out, indent=2))
        raise SystemExit("Nothing left in replay/. All held-back months have been replayed.")

    month = plan["month"]
    y, m = (int(x) for x in month.split("-"))
    file_name = config.month_file_name(y, m)
    if plan["action"] == "land":
        # Log first, then move: a crash after this line is resumed on the next attempt.
        spark.sql(
            f"INSERT INTO {log_table} VALUES "
            f"('{month}', '{LANDING}', '{file_name}', current_timestamp(), NULL)"
        )
    out["move"] = move_file(f"{replay_dir}/{file_name}", f"{landing_dir}/{file_name}")
    out["month"] = month
    print(json.dumps(out, indent=2))
    return out


if __name__ == "__main__":
    main()
