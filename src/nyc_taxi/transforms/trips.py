"""Trip transforms used by the pipeline (Phase 3, decisions D-26 to D-29).

Every function takes and returns a Spark DataFrame and has no Databricks-only calls, so it
runs the same in local PySpark tests and in the Lakeflow pipeline (`src/pipeline/`).

Flow:  bronze raw rows --standardize--> typed rows --flag_trips--> rows + quarantine_reasons
       --valid_trips--> silver.yellow_trips      --quarantined_trips--> silver.yellow_trips_quarantine
"""

from __future__ import annotations

from pyspark.sql import Column, DataFrame, Window
from pyspark.sql import functions as F

# Raw TLC column -> (silver column, type). Spark resolves column names case-insensitively,
# so "Airport_fee" also matches files that spell it "airport_fee".
COLUMN_MAP: list[tuple[str, str, str]] = [
    ("VendorID", "vendor_id", "int"),
    ("tpep_pickup_datetime", "pickup_ts", "timestamp_ntz"),
    ("tpep_dropoff_datetime", "dropoff_ts", "timestamp_ntz"),
    ("passenger_count", "passenger_count", "int"),
    ("trip_distance", "trip_distance", "double"),
    ("RatecodeID", "ratecode_id", "int"),
    ("store_and_fwd_flag", "store_and_fwd_flag", "string"),
    ("PULocationID", "pu_location_id", "int"),
    ("DOLocationID", "do_location_id", "int"),
    ("payment_type", "payment_type", "int"),
    ("fare_amount", "fare_amount", "double"),
    ("extra", "extra", "double"),
    ("mta_tax", "mta_tax", "double"),
    ("tip_amount", "tip_amount", "double"),
    ("tolls_amount", "tolls_amount", "double"),
    ("improvement_surcharge", "improvement_surcharge", "double"),
    ("total_amount", "total_amount", "double"),
    ("congestion_surcharge", "congestion_surcharge", "double"),
    ("Airport_fee", "airport_fee", "double"),
    ("cbd_congestion_fee", "cbd_congestion_fee", "double"),
    ("request_source", "request_source", "string"),  # only in files from 2026-06 (D-24)
]
BUSINESS_COLUMNS = [silver for _, silver, _ in COLUMN_MAP]

# Rows failing any of these go to quarantine, with the rule names as reasons (D-27).
# `non_negative_amounts` moved to WARN_RULES (D-49): only reversals are quarantined, see REFUND_REASON.
QUARANTINE_RULES: dict[str, str] = {
    "pickup_ts_present": "pickup_ts IS NOT NULL",
    "dropoff_ts_present": "dropoff_ts IS NOT NULL",
    "positive_duration": "dropoff_ts > pickup_ts",
    "duration_at_most_24h": "dropoff_ts <= pickup_ts + INTERVAL 24 HOURS",
    "pickup_in_file_month": "date_format(pickup_ts, 'yyyy-MM') = source_month",
    "known_pickup_zone": "pu_location_id BETWEEN 1 AND 263",
    "distance_0_to_200_miles": "trip_distance BETWEEN 0 AND 200",
}
DUPLICATE_REASON = "duplicate"

# A negative-fare row that cancels a positive trip with the same pickup/dropoff times, zones and |fare|
# (D-49).
# Counting both would double-count one trip, so the negative row is quarantined. The positive original stays.
REFUND_REASON = "refund_reversal"
REFUND_MATCH_COLUMNS = ["pickup_ts", "dropoff_ts", "pu_location_id", "do_location_id"]

# Kept in silver but counted (expectation "warn"): too common or too harmless to drop (D-27).
WARN_RULES: dict[str, str] = {
    "passenger_count_present": "passenger_count IS NOT NULL",
    "known_vendor": "vendor_id IN (1, 2, 6, 7)",
    "known_rate_code": "ratecode_id BETWEEN 1 AND 6 OR ratecode_id = 99",
    "nonzero_distance": "trip_distance > 0",
    # Before D-49 this was a quarantine rule. Negative amounts without a positive twin are kept as trips:
    # demand counts must not depend on how a fare was recorded (2025-10/11, vendor 2, payment type 0).
    "non_negative_amounts": "fare_amount >= 0 AND total_amount >= 0",
}

# Ingest must never lose file lineage: a null here fails the pipeline update (D-27).
BRONZE_FAIL_RULES: dict[str, str] = {"source_file_present": "_source_file IS NOT NULL"}

_MONTH_FROM_PATH = r"(\d{4}-\d{2})\.parquet$"


def _col_or_null(df: DataFrame, name: str, dtype: str) -> Column:
    present = {c.lower() for c in df.columns}
    return F.col(name).cast(dtype) if name.lower() in present else F.lit(None).cast(dtype)


def standardize(bronze: DataFrame) -> DataFrame:
    """Typed, snake_case trip rows + lineage columns.

    Timestamps become TIMESTAMP_NTZ: TLC times are New York wall-clock times with no zone (D-26).
    Columns missing from older files (e.g. request_source) come out as typed nulls.
    """
    cols = [_col_or_null(bronze, raw, dtype).alias(silver) for raw, silver, dtype in COLUMN_MAP]
    return bronze.select(
        *cols,
        F.col("_source_file"),
        F.col("_ingested_at"),
        F.regexp_extract("_source_file", _MONTH_FROM_PATH, 1).alias("source_month"),
    )


def _failed_rules(rules: dict[str, str]) -> Column:
    """Array of rule names whose condition is false or null for the row."""
    checks = [F.when(~F.coalesce(F.expr(cond), F.lit(False)), F.lit(name)) for name, cond in rules.items()]
    return F.filter(F.array(*checks), lambda x: x.isNotNull())


def flag_trips(trips: DataFrame) -> DataFrame:
    """Add `quarantine_reasons` (array<string>, empty = valid) and `is_quarantined`.

    Exact duplicates over all business columns keep the first copy (earliest ingest, then file name);
    later copies get the reason "duplicate". A negative-fare row with a positive twin gets
    "refund_reversal" (D-49).
    """
    order = Window.partitionBy(*BUSINESS_COLUMNS).orderBy("_ingested_at", "_source_file")
    twins = Window.partitionBy(*REFUND_MATCH_COLUMNS, F.abs("fare_amount"))
    reasons = _failed_rules(QUARANTINE_RULES)
    is_reversal = (F.col("fare_amount") < 0) & F.coalesce(F.col("_twin_max_fare") > 0, F.lit(False))
    flagged = (
        trips.withColumn("_copy_no", F.row_number().over(order))
        .withColumn("_twin_max_fare", F.max("fare_amount").over(twins))
        .withColumn("quarantine_reasons", reasons)
        .withColumn("quarantine_reasons", _append_if(is_reversal, REFUND_REASON))
        .withColumn("quarantine_reasons", _append_if(F.col("_copy_no") > 1, DUPLICATE_REASON))
    )
    flagged = flagged.drop("_copy_no", "_twin_max_fare")
    return flagged.withColumn("is_quarantined", F.size("quarantine_reasons") > 0)


def _append_if(condition: Column, reason: str) -> Column:
    current = F.col("quarantine_reasons")
    return F.when(condition, F.array_append(current, F.lit(reason))).otherwise(current)


def valid_trips(flagged: DataFrame) -> DataFrame:
    """Silver trips: valid rows plus derived columns used by gold and ML."""
    return (
        flagged.filter(~F.col("is_quarantined"))
        .drop("quarantine_reasons", "is_quarantined")
        .withColumn("pickup_date", F.to_date("pickup_ts"))
        .withColumn("pickup_hour", F.date_trunc("hour", "pickup_ts").cast("timestamp_ntz"))
        .withColumn("trip_duration_min", F.expr("timestampdiff(SECOND, pickup_ts, dropoff_ts)") / 60.0)
    )


def quarantined_trips(flagged: DataFrame) -> DataFrame:
    """Rejected rows with all reasons and the first one as `primary_reason`."""
    return (
        flagged.filter(F.col("is_quarantined"))
        .drop("is_quarantined")
        .withColumn("primary_reason", F.element_at("quarantine_reasons", 1))
    )


def clean_zones(raw_csv: DataFrame) -> DataFrame:
    """taxi_zone_lookup.csv -> location_id, borough, zone, service_zone."""
    return raw_csv.select(
        F.col("LocationID").cast("int").alias("location_id"),
        F.col("Borough").alias("borough"),
        F.col("Zone").alias("zone"),
        F.col("service_zone"),
    )
