"""Feature table from gold.zone_hour_demand (Phase 4, D-33, D-34). Spark, unit-tested locally.

Every feature is at least HORIZON_HOURS (168 h) older than the target hour, so a model trained
on these features can forecast 7 days ahead with no look-ahead.
"""

from __future__ import annotations

from datetime import date, datetime

from pyspark.sql import DataFrame, Window
from pyspark.sql import functions as F

from nyc_taxi.config import HORIZON_HOURS

_ORIGIN = "TIMESTAMP_NTZ'2000-01-01 00:00:00'"

LAG_HOURS = (168, 336, 504, 672)  # same hour 1, 2, 3, 4 weeks earlier
FEATURES = [
    "pu_location_id",  # categorical in LightGBM
    "hour_of_day",
    "day_of_week",
    "is_weekend",
    "is_holiday",
    "lag_168",
    "lag_336",
    "lag_504",
    "lag_672",
    "same_hour_mean_4w",
    "roll_mean_24h_lag168",
    "roll_mean_168h_lag168",
    "slot_mean_all_lag168",
    "zone_mean_all_lag168",
    "slot_weeks_lag168",
]
CATEGORICAL = ["pu_location_id"]
TARGET = "trip_count"
# Oldest data each feature needs, in hours before the target. Checked by tests: all >= HORIZON_HOURS.
FEATURE_MIN_AGE_HOURS = {f"lag_{k}": k for k in LAG_HOURS} | {
    "same_hour_mean_4w": 168,
    "roll_mean_24h_lag168": 168,
    "roll_mean_168h_lag168": 168,
    "slot_mean_all_lag168": 168,
    "zone_mean_all_lag168": 168,
    "slot_weeks_lag168": 168,
}
# Starting point the model corrects (D-37): leak-free long-run slot mean, else zone mean, else 0.
BASE = "base_slot_mean"


def dense_demand(
    zone_hour: DataFrame,
    zone_ids: list[int],
    start: datetime,
    end: datetime,
    skip_hours: list[datetime],
) -> DataFrame:
    """Full zone x local-hour grid from start to end (inclusive) with trip_count, zeros filled.

    `skip_hours` are wall-clock hours that do not exist (DST spring-forward); they get no rows,
    so a missing hour is never mistaken for zero demand (D-34).
    """
    spark = zone_hour.sparkSession
    hours = spark.sql(
        f"SELECT explode(sequence(TIMESTAMP_NTZ'{start:%Y-%m-%d %H:%M:%S}', "
        f"TIMESTAMP_NTZ'{end:%Y-%m-%d %H:%M:%S}', INTERVAL 1 HOUR)) AS pickup_hour"
    )
    if skip_hours:
        skip = [F.lit(h).cast("timestamp_ntz") for h in skip_hours]
        hours = hours.filter(~F.col("pickup_hour").isin(*skip))
    zones = spark.createDataFrame([(int(z),) for z in zone_ids], "pu_location_id int")
    demand = zone_hour.select("pu_location_id", "pickup_hour", "trip_count")
    return (
        zones.crossJoin(hours)
        .join(demand, ["pu_location_id", "pickup_hour"], "left")
        .withColumn("trip_count", F.coalesce("trip_count", F.lit(0)).cast("int"))
    )


def with_future_hours(
    dense: DataFrame, zone_ids: list[int], start: datetime, end: datetime, skip_hours: list[datetime]
) -> DataFrame:
    """Append rows for future hours (start..end) with trip_count NULL, for scoring (D-44).

    NULL, not 0: window features ignore NULLs, so future rows never feed into other rows' lags.
    """
    spark = dense.sparkSession
    hours = spark.sql(
        f"SELECT explode(sequence(TIMESTAMP_NTZ'{start:%Y-%m-%d %H:%M:%S}', "
        f"TIMESTAMP_NTZ'{end:%Y-%m-%d %H:%M:%S}', INTERVAL 1 HOUR)) AS pickup_hour"
    )
    if skip_hours:
        skip = [F.lit(h).cast("timestamp_ntz") for h in skip_hours]
        hours = hours.filter(~F.col("pickup_hour").isin(*skip))
    zones = spark.createDataFrame([(int(z),) for z in zone_ids], "pu_location_id int")
    future = zones.crossJoin(hours).withColumn("trip_count", F.lit(None).cast("int"))
    return dense.unionByName(future)


def add_features(dense: DataFrame, holidays: list[date]) -> DataFrame:
    """Lag, rolling and calendar features. Uses an hour index so DST gaps do not shift lags."""
    df = dense.withColumn("hour_idx", F.expr(f"timestampdiff(HOUR, {_ORIGIN}, pickup_hour)"))
    w = Window.partitionBy("pu_location_id").orderBy("hour_idx")
    y = F.col("trip_count").cast("double")
    for k in LAG_HOURS:
        df = df.withColumn(f"lag_{k}", F.max(y).over(w.rangeBetween(-k, -k)))
    present = F.filter(F.array(*[F.col(f"lag_{k}") for k in LAG_HOURS]), lambda x: x.isNotNull())
    total = F.aggregate(present, F.lit(0.0), lambda acc, x: acc + x)
    # Null (not a divide-by-zero error under ANSI mode) when no lag is available yet.
    df = df.withColumn("same_hour_mean_4w", F.when(F.size(present) > 0, total / F.size(present)))
    h = HORIZON_HOURS
    df = df.withColumn("roll_mean_24h_lag168", F.avg(y).over(w.rangeBetween(-(h + 23), -h)))
    df = df.withColumn("roll_mean_168h_lag168", F.avg(y).over(w.rangeBetween(-(h + 167), -h)))
    hol = [F.lit(d) for d in holidays] or [F.lit(None).cast("date")]
    df = (
        df.withColumn("pickup_date", F.to_date("pickup_hour"))
        .withColumn("hour_of_day", F.hour("pickup_hour"))
        .withColumn("day_of_week", F.dayofweek("pickup_hour"))  # 1 = Sunday
        .withColumn("is_weekend", F.col("day_of_week").isin(1, 7).cast("int"))
        .withColumn("is_holiday", F.col("pickup_date").isin(*hol).cast("int"))
    )
    # Long-run averages over ALL history that is at least HORIZON_HOURS old (expanding windows).
    # Same idea as the historical-mean baseline, but without look-ahead (D-34).
    slot = Window.partitionBy("pu_location_id", "day_of_week", "hour_of_day").orderBy("hour_idx")
    past_slot = slot.rangeBetween(Window.unboundedPreceding, -h)
    return (
        df.withColumn("slot_mean_all_lag168", F.avg(y).over(past_slot))
        .withColumn("slot_weeks_lag168", F.count(y).over(past_slot))  # how many weeks the slot mean uses
        .withColumn("zone_mean_all_lag168", F.avg(y).over(w.rangeBetween(Window.unboundedPreceding, -h)))
        .withColumn(BASE, F.coalesce("slot_mean_all_lag168", "zone_mean_all_lag168", F.lit(0.0)))
    )
