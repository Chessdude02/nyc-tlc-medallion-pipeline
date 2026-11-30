"""Lakeflow pipeline: bronze -> silver (+ quarantine) -> gold (Phase 3, D-26 to D-30).

Only dataset definitions live here; all logic is in nyc_taxi.transforms (unit-tested locally).
The pipeline root_path is src/, so `nyc_taxi` is importable. `spark` is provided by the pipeline runtime.
"""

from pyspark import pipelines as dp
from pyspark.sql import functions as F

from nyc_taxi import config
from nyc_taxi.transforms import gold, trips

CATALOG = spark.conf.get(config.PIPELINE_CONF_CATALOG, config.DEFAULT_CATALOG)  # noqa: F821
N = config.Names(catalog=CATALOG)


def _zones_from_file():
    """Zone lookup read straight from the Volume file (12 KB).

    Gold uses this instead of reading silver.taxi_zones: in update 989067dc gold ran before
    taxi_zones was filled and every borough came out null (D-32).
    """
    path = N.volume_path(f"{config.FOLDER_REFERENCE}/{config.ZONE_LOOKUP_FILE}")
    return trips.clean_zones(spark.read.option("header", True).csv(path))  # noqa: F821


# ---------- bronze ----------
@dp.table(
    table_properties=config.NTZ_TABLE_PROPERTIES,
    name=N.table(config.SCHEMA_BRONZE, config.TABLE_BRONZE_TRIPS),
    comment="Raw TLC yellow trips as delivered, plus _source_file and _ingested_at.",
)
@dp.expect_all_or_fail(trips.BRONZE_FAIL_RULES)
def yellow_trips_raw():
    # Auto Loader; schema inferred from Parquet. A new column stops the stream once and is
    # added on restart (default schema evolution mode addNewColumns, D-29).
    return (
        spark.readStream.format("cloudFiles")  # noqa: F821
        .option("cloudFiles.format", "parquet")
        .load(N.volume_path(config.FOLDER_LANDING_YELLOW))
        .select(
            "*",
            F.col("_metadata.file_path").alias("_source_file"),
            F.current_timestamp().alias("_ingested_at"),
        )
    )


# ---------- silver ----------
@dp.materialized_view(
    table_properties=config.NTZ_TABLE_PROPERTIES,
    name=config.TABLE_FLAGGED_TRIPS,
    private=True,
    comment="Standardized trips with quarantine_reasons; feeds silver and quarantine.",
)
# "warn" here only records per-rule pass/fail metrics; the split into silver/quarantine is below (D-27).
@dp.expect_all(trips.QUARANTINE_RULES)
def yellow_trips_flagged():
    raw = spark.read.table(N.table(config.SCHEMA_BRONZE, config.TABLE_BRONZE_TRIPS))  # noqa: F821
    return trips.flag_trips(trips.standardize(raw))


@dp.materialized_view(
    table_properties=config.NTZ_TABLE_PROPERTIES,
    name=N.table(config.SCHEMA_SILVER, config.TABLE_SILVER_TRIPS),
    comment="Valid, typed, deduplicated trips. Timestamps are New York local time (TIMESTAMP_NTZ).",
)
@dp.expect_all(trips.WARN_RULES)
def yellow_trips():
    return trips.valid_trips(spark.read.table(config.TABLE_FLAGGED_TRIPS))  # noqa: F821


@dp.materialized_view(
    table_properties=config.NTZ_TABLE_PROPERTIES,
    name=N.table(config.SCHEMA_SILVER, config.TABLE_QUARANTINE),
    comment="Rejected trips with quarantine_reasons (all failed rules) and primary_reason.",
)
def yellow_trips_quarantine():
    return trips.quarantined_trips(spark.read.table(config.TABLE_FLAGGED_TRIPS))  # noqa: F821


@dp.materialized_view(
    table_properties=config.NTZ_TABLE_PROPERTIES,
    name=N.table(config.SCHEMA_SILVER, config.TABLE_ZONES),
    comment="TLC taxi zone lookup.",
)
@dp.expect_or_fail("location_id_present", "location_id IS NOT NULL")
def taxi_zones():
    return _zones_from_file()


# ---------- gold ----------
@dp.materialized_view(
    table_properties=config.NTZ_TABLE_PROPERTIES,
    name=N.table(config.SCHEMA_GOLD, config.TABLE_ZONE_HOUR_DEMAND),
    comment="Trips per pickup zone and local hour (hours with zero trips are not rows; see D-28).",
)
def zone_hour_demand():
    silver = spark.read.table(N.table(config.SCHEMA_SILVER, config.TABLE_SILVER_TRIPS))  # noqa: F821
    zones = _zones_from_file()  # not silver.taxi_zones (D-32)
    return gold.zone_hour_demand(silver, zones)


@dp.materialized_view(
    table_properties=config.NTZ_TABLE_PROPERTIES,
    name=N.table(config.SCHEMA_GOLD, config.TABLE_DAILY_BOROUGH),
    comment="Trips, amounts, distance and duration per pickup date and borough.",
)
def daily_borough_summary():
    silver = spark.read.table(N.table(config.SCHEMA_SILVER, config.TABLE_SILVER_TRIPS))  # noqa: F821
    zones = _zones_from_file()  # not silver.taxi_zones (D-32)
    return gold.daily_borough_summary(silver, zones)
