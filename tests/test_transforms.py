"""Unit tests for nyc_taxi.transforms on small hand-made rows (local PySpark)."""

from datetime import datetime

import pytest

from nyc_taxi.transforms import gold, trips

pytestmark = pytest.mark.spark

RAW_SCHEMA = (
    "VendorID int, tpep_pickup_datetime timestamp_ntz, tpep_dropoff_datetime timestamp_ntz, "
    "passenger_count bigint, trip_distance double, RatecodeID bigint, store_and_fwd_flag string, "
    "PULocationID int, DOLocationID int, payment_type bigint, fare_amount double, extra double, "
    "mta_tax double, tip_amount double, tolls_amount double, improvement_surcharge double, "
    "total_amount double, congestion_surcharge double, Airport_fee double, cbd_congestion_fee double, "
    "_source_file string, _ingested_at timestamp"
)
FILE_JAN = "/Volumes/nyc_taxi/raw/tlc/landing/yellow/yellow_tripdata_2026-01.parquet"
INGEST = datetime(2026, 11, 29, 12, 0)


def raw_row(pickup=datetime(2026, 1, 5, 8, 10), dropoff=datetime(2026, 1, 5, 8, 25), pu=161, dist=2.0,
            fare=12.5, total=18.0, passengers=1, vendor=2, rate=1, source=FILE_JAN, ingested=INGEST):
    return (vendor, pickup, dropoff, passengers, dist, rate, "N", pu, 236, 1, fare, 0.0, 0.5, 2.0, 0.0,
            1.0, total, 2.5, 0.0, 0.75, source, ingested)


def make_raw(spark, rows):
    return spark.createDataFrame(rows, RAW_SCHEMA)


def reasons_by_fare(flagged):
    return {r.fare_amount: sorted(r.quarantine_reasons) for r in flagged.collect()}


def test_standardize_names_types_and_lineage(spark):
    df = trips.standardize(make_raw(spark, [raw_row()]))
    types = dict(df.dtypes)
    assert types["pickup_ts"] == "timestamp_ntz"
    assert types["vendor_id"] == "int" and types["passenger_count"] == "int"
    assert types["request_source"] == "string"  # missing in pre-2026-06 files -> typed null
    row = df.collect()[0]
    assert row.request_source is None
    assert row.source_month == "2026-01"
    assert row.pickup_ts == datetime(2026, 1, 5, 8, 10)  # wall clock unchanged (D-26)
    assert row.airport_fee == 0.0 and row.cbd_congestion_fee == 0.75


def test_standardize_keeps_new_column_when_present(spark):
    from pyspark.sql import functions as F

    raw = make_raw(spark, [raw_row()]).withColumn("request_source", F.lit("app"))
    assert trips.standardize(raw).collect()[0].request_source == "app"


def test_each_quarantine_rule(spark):
    d = datetime
    rows = [
        raw_row(fare=1.0),  # valid
        raw_row(fare=2.0, dropoff=d(2026, 1, 5, 8, 10)),  # zero duration
        raw_row(fare=3.0, dropoff=d(2026, 1, 6, 9, 0)),  # > 24 h
        raw_row(fare=4.0, pickup=d(2025, 12, 31, 23, 50), dropoff=d(2026, 1, 1, 0, 5)),  # outside file month
        raw_row(fare=5.0, pu=264),  # unknown zone
        raw_row(fare=6.0, dist=250.0),  # too far
        raw_row(fare=-7.0, total=-7.0),  # negative amounts, no positive twin: kept (warn, D-49)
        raw_row(fare=8.0, pickup=None),  # null pickup -> several rules fail, nulls count as failures
    ]
    got = reasons_by_fare(trips.flag_trips(trips.standardize(make_raw(spark, rows))))
    assert got[1.0] == []
    assert got[2.0] == ["positive_duration"]
    assert got[3.0] == ["duration_at_most_24h"]
    assert got[4.0] == ["pickup_in_file_month"]
    assert got[5.0] == ["known_pickup_zone"]
    assert got[6.0] == ["distance_0_to_200_miles"]
    assert got[-7.0] == []
    assert "pickup_ts_present" in got[8.0] and "positive_duration" in got[8.0]


def test_duplicates_keep_first_ingested_copy(spark):
    first = raw_row(ingested=datetime(2026, 11, 29, 10, 0))
    second = raw_row(ingested=datetime(2026, 11, 29, 11, 0))
    flagged = trips.flag_trips(trips.standardize(make_raw(spark, [second, first])))
    rows = sorted(flagged.collect(), key=lambda r: r._ingested_at)
    assert rows[0].quarantine_reasons == []
    assert rows[1].quarantine_reasons == ["duplicate"]


def test_valid_plus_quarantine_equals_input(spark):
    rows = [raw_row(fare=float(i)) for i in range(5)]
    rows += [raw_row(fare=-1.0, total=-1.0), raw_row(fare=9.0, pu=265)]  # -1.0 reverses the 1.0 trip
    flagged = trips.flag_trips(trips.standardize(make_raw(spark, rows)))
    valid, quarantined = trips.valid_trips(flagged), trips.quarantined_trips(flagged)
    assert valid.count() + quarantined.count() == len(rows)
    assert valid.count() == 5
    assert {r.primary_reason for r in quarantined.collect()} == {"refund_reversal", "known_pickup_zone"}
    assert "quarantine_reasons" not in valid.columns


def test_refund_reversal_needs_a_matching_positive_trip(spark):
    d = datetime
    other_time = dict(pickup=d(2026, 1, 5, 9, 0), dropoff=d(2026, 1, 5, 9, 20))
    rows = [
        raw_row(fare=12.5, total=18.0),  # original trip
        raw_row(fare=-12.5, total=-18.0),  # its reversal -> quarantined
        raw_row(fare=-20.0, total=5.0, **other_time),  # negative fare, no twin -> kept as a trip
        raw_row(fare=-9.0, total=-9.0, pu=162),  # same times, different zone -> not a twin -> kept
        raw_row(fare=-12.5, total=-18.0, pickup=d(2026, 1, 5, 8, 11)),  # pickup differs -> kept
    ]
    flagged = trips.flag_trips(trips.standardize(make_raw(spark, rows)))
    got = sorted((r.fare_amount, r.pu_location_id, tuple(r.quarantine_reasons)) for r in flagged.collect())
    assert got == [
        (-20.0, 161, ()),
        (-12.5, 161, ()),
        (-12.5, 161, ("refund_reversal",)),
        (-9.0, 162, ()),
        (12.5, 161, ()),
    ]


def test_valid_trips_derived_columns(spark):
    v = trips.valid_trips(trips.flag_trips(trips.standardize(make_raw(spark, [raw_row()])))).collect()[0]
    assert v.pickup_hour == datetime(2026, 1, 5, 8, 0)
    assert str(v.pickup_date) == "2026-01-05"
    assert v.trip_duration_min == 15.0


def test_warn_rules_do_not_quarantine(spark):
    raw = make_raw(spark, [raw_row(passengers=None, rate=None, dist=0.0)])
    flagged = trips.flag_trips(trips.standardize(raw))
    assert flagged.collect()[0].quarantine_reasons == []


def test_rule_names_unique_and_separate():
    assert not set(trips.QUARANTINE_RULES) & set(trips.WARN_RULES)
    assert trips.DUPLICATE_REASON not in trips.QUARANTINE_RULES
    assert trips.REFUND_REASON not in trips.QUARANTINE_RULES and trips.REFUND_REASON != trips.DUPLICATE_REASON


def zones_df(spark):
    raw = spark.createDataFrame(
        [("161", "Manhattan", "Midtown Center", "Yellow Zone"), ("132", "Queens", "JFK Airport", "Airports")],
        "LocationID string, Borough string, Zone string, service_zone string",
    )
    return trips.clean_zones(raw)


def test_clean_zones(spark):
    z = zones_df(spark)
    assert dict(z.dtypes)["location_id"] == "int"
    assert {r.zone for r in z.collect()} == {"Midtown Center", "JFK Airport"}


def test_zone_hour_demand_and_daily_borough(spark):
    d = datetime
    rows = [
        raw_row(fare=10.0, pickup=d(2026, 1, 5, 8, 5), dropoff=d(2026, 1, 5, 8, 15)),
        raw_row(fare=20.0, pickup=d(2026, 1, 5, 8, 50), dropoff=d(2026, 1, 5, 9, 10)),
        raw_row(fare=30.0, pickup=d(2026, 1, 5, 9, 1), dropoff=d(2026, 1, 5, 9, 21)),
        raw_row(fare=40.0, pu=132, pickup=d(2026, 1, 5, 9, 2), dropoff=d(2026, 1, 5, 9, 40)),
    ]
    silver = trips.valid_trips(trips.flag_trips(trips.standardize(make_raw(spark, rows))))
    demand = gold.zone_hour_demand(silver, zones_df(spark)).collect()
    zh = {(r.pu_location_id, r.hour_of_day): r for r in demand}
    assert zh[(161, 8)].trip_count == 2 and zh[(161, 8)].avg_fare == 15.0
    assert zh[(161, 9)].trip_count == 1 and zh[(132, 9)].zone == "JFK Airport"
    assert zh[(161, 8)].day_of_week == 2  # 2026-01-05 is a Monday
    daily = {r.borough: r for r in gold.daily_borough_summary(silver, zones_df(spark)).collect()}
    assert daily["Manhattan"].trip_count == 3 and daily["Queens"].trip_count == 1


def test_gold_fare_averages_skip_negative_fares(spark):
    d = datetime
    rows = [
        raw_row(fare=10.0, total=12.0, pickup=d(2026, 1, 5, 8, 5), dropoff=d(2026, 1, 5, 8, 15)),
        raw_row(fare=-30.0, total=4.0, pickup=d(2026, 1, 5, 8, 20), dropoff=d(2026, 1, 5, 8, 40)),  # D-49
    ]
    silver = trips.valid_trips(trips.flag_trips(trips.standardize(make_raw(spark, rows))))
    (zh,) = gold.zone_hour_demand(silver, zones_df(spark)).collect()
    assert zh.trip_count == 2 and zh.avg_fare == 10.0
    (daily,) = gold.daily_borough_summary(silver, zones_df(spark)).collect()
    assert daily.trip_count == 2 and daily.avg_fare == 10.0 and daily.total_amount_sum == 16.0
