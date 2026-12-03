"""Gold aggregates (Phase 3, D-28). Inputs are silver trips and cleaned zones.

Silver keeps some trips with a negative fare (D-49), so fare averages ignore negative fares.
`total_amount_sum` is a plain sum and includes negative totals.
"""

from __future__ import annotations

from pyspark.sql import Column, DataFrame
from pyspark.sql import functions as F


def _avg_fare() -> Column:
    return F.round(F.avg(F.when(F.col("fare_amount") >= 0, F.col("fare_amount"))), 2).alias("avg_fare")


def zone_hour_demand(trips: DataFrame, zones: DataFrame) -> DataFrame:
    """One row per pickup zone and local hour that had at least one trip.

    Hours with zero trips are NOT rows here; the ML feature step builds the full zone x hour grid
    and fills zeros (D-28), because "no row" and "zero demand" must not be confused.
    """
    agg = trips.groupBy("pu_location_id", "pickup_hour").agg(
        F.count(F.lit(1)).alias("trip_count"),
        _avg_fare(),
        F.round(F.avg("trip_distance"), 3).alias("avg_distance_mi"),
        F.round(F.avg("trip_duration_min"), 2).alias("avg_duration_min"),
    )
    z = zones.select(F.col("location_id").alias("pu_location_id"), "borough", "zone")
    return (
        agg.join(z, "pu_location_id", "left")
        .withColumn("pickup_date", F.to_date("pickup_hour"))
        .withColumn("hour_of_day", F.hour("pickup_hour"))
        .withColumn("day_of_week", F.dayofweek("pickup_hour"))  # 1 = Sunday ... 7 = Saturday
        .select(
            "pu_location_id", "borough", "zone", "pickup_hour", "pickup_date", "hour_of_day", "day_of_week",
            "trip_count", "avg_fare", "avg_distance_mi", "avg_duration_min",
        )
    )


def daily_borough_summary(trips: DataFrame, zones: DataFrame) -> DataFrame:
    """One row per pickup date and pickup borough."""
    z = zones.select(F.col("location_id").alias("pu_location_id"), "borough")
    return (
        trips.join(z, "pu_location_id", "left")
        .groupBy("pickup_date", "borough")
        .agg(
            F.count(F.lit(1)).alias("trip_count"),
            F.round(F.sum("total_amount"), 2).alias("total_amount_sum"),
            _avg_fare(),
            F.round(F.avg("trip_distance"), 3).alias("avg_distance_mi"),
            F.round(F.avg("trip_duration_min"), 2).alias("avg_duration_min"),
        )
    )
