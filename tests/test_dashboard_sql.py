"""Run every dashboard query on small local tables with the real table names (minus the catalog)."""

from datetime import date, datetime
from pathlib import Path

import pytest

pytestmark = pytest.mark.spark
SQL_DIR = Path(__file__).resolve().parents[1] / "src" / "dashboards" / "sql"


@pytest.fixture(scope="module")
def tables(spark):
    for db in ("ml", "gold", "silver"):
        spark.sql(f"CREATE DATABASE IF NOT EXISTS {db}")
    ev = [
        (datetime(2026, 11, 30, 5), "r1", "5", "lightgbm", "eval_2026-04", "all", 0.185),
        (datetime(2026, 11, 30, 5), "r1", "5", "historical_mean", "eval_2026-04", "all", 0.193),
        (datetime(2026, 11, 30, 5), "r1", "5", "champion_deployed", "eval_2026-04", "all", 0.199),
        (datetime(2026, 11, 30, 5), "r1", "5", "seasonal_naive", "eval_2026-04", "all", 0.213),
        (
            datetime(2026, 11, 30, 6),
            "r2",
            "5",
            "lightgbm",
            "eval_2026-04",
            "all",
            0.180,
        ),  # re-run: latest wins
        (datetime(2026, 11, 29, 5), "r0", "4", "model", "test", "all", 0.197),  # Phase 4 row: excluded
    ]
    spark.createDataFrame(
        [(*r[:6], 10, 100.0, 1.0, 2.0, r[6]) for r in ev],
        "run_utc timestamp, mlflow_run_id string, model_version string, model string, split string, "
        "bucket string, "
        "rows bigint, actual_trips double, mae double, rmse double, wape double",
    ).write.mode("overwrite").saveAsTable("ml.model_evaluation")
    zh = []
    for month, trips in ((1, 100), (2, 100), (3, 100), (4, 100), (5, 120)):
        for z, share in ((1, 10), (2, 5), (3, 1), (4, 1), (5, 1)):
            zh.append((z, datetime(2026, month, 1, 8), date(2026, month, 1), trips * share // 10))
    zh.append((1, datetime(2026, 5, 2, 9), date(2026, 5, 2), 7))
    spark.createDataFrame(
        zh, "pu_location_id int, pickup_hour timestamp_ntz, pickup_date date, trip_count bigint"
    ).write.mode("overwrite").saveAsTable("gold.zone_hour_demand")
    preds = [
        (datetime(2026, 5, 1), datetime(2026, 5, 1, 8), 1, 110.0, "5", "lightgbm_correction"),
        (datetime(2026, 5, 1), datetime(2026, 5, 2, 9), 1, 5.0, "5", "lightgbm_correction"),
        (
            datetime(2026, 7, 1),
            datetime(2026, 7, 1, 8),
            1,
            50.0,
            "6",
            "lightgbm_correction",
        ),  # no actuals yet
    ]
    spark.createDataFrame(
        [(*p, datetime(2026, 12, 1)) for p in preds],
        "forecast_origin timestamp_ntz, pickup_hour timestamp_ntz, pu_location_id int, "
        "predicted_trips double, "
        "model_version string, model_type string, scored_at timestamp",
    ).write.mode("overwrite").saveAsTable("gold.demand_predictions")
    spark.createDataFrame([("2026-04",)] * 97, "source_month string").write.mode("overwrite").saveAsTable(
        "silver.yellow_trips"
    )
    spark.createDataFrame([("2026-04",)] * 3, "source_month string").write.mode("overwrite").saveAsTable(
        "silver.yellow_trips_quarantine"
    )
    return spark


def run(spark, name):
    sql = (SQL_DIR / f"{name}.sql").read_text(encoding="utf-8").replace("nyc_taxi.", "")
    return spark.sql(sql).collect()


def test_eval_by_month_keeps_latest_run_and_only_replay_months(tables):
    rows = {(r.month, r.model): r.wape for r in run(tables, "eval_by_month")}
    assert rows[("2026-04", "lightgbm")] == 0.18
    assert all(m == "2026-04" for m, _ in rows)


def test_champion_history_pivots_models(tables):
    (r,) = run(tables, "champion_history")
    assert (r.month, r.lightgbm_wape, r.historical_mean_wape, r.deployed_champion_wape) == (
        "2026-04",
        0.18,
        0.193,
        0.199,
    )


def test_forecast_weeks_scores_only_landed_weeks(tables):
    rows = {r.forecast_week: r for r in run(tables, "forecast_weeks")}
    may, july = rows["2026-05-01"], rows["2026-07-01"]
    # actuals: 120 (05-01 08:00) + 7 (05-02 09:00); errors |110-120| + |5-7| = 12
    assert (
        may.status == "scored" and may.actual_trips == 127 and may.wape == pytest.approx(round(12 / 127, 4))
    )
    assert july.status == "waiting for actuals" and july.wape is None


def test_table_queries_come_back_sorted(tables):
    """The forecast weeks table showed 07, 05, 06, 08 on Databricks (2026-12-03): no ORDER BY."""
    weeks = [r.forecast_week for r in run(tables, "forecast_weeks")]
    assert weeks == sorted(weeks)
    for name in ("champion_history", "quality_by_month"):
        assert (SQL_DIR / f"{name}.sql").read_text(encoding="utf-8").rstrip().endswith("ORDER BY month")


def test_forecast_daily_excludes_hours_without_actuals(tables):
    days = {r.day: (r.predicted_trips, r.actual_trips) for r in run(tables, "forecast_vs_actual_daily")}
    assert days == {date(2026, 5, 1): (110, 120), date(2026, 5, 2): (5, 7)}


def test_demand_by_tier_indexes_first_month(tables):
    rows = {(r.month, r.tier): r for r in run(tables, "demand_by_tier")}
    assert rows[("2026-01", "busy")].index_first_month_100 == 100.0
    assert rows[("2026-05", "busy")].trips == 127  # 120 at 08:00 + 7 at 09:00
    assert {t for _, t in rows} == {"busy", "mid", "quiet"}
    assert rows[("2026-05", "busy")].month_start == date(2026, 5, 1)


def test_quality_by_month(tables):
    (r,) = run(tables, "quality_by_month")
    assert (r.month, r.silver_rows, r.quarantined_rows, r.quarantined_pct) == ("2026-04", 97, 3, 3.0)


def test_every_widget_field_exists_in_its_dataset(tables):
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "build_dashboard", Path(__file__).resolve().parents[1] / "scripts" / "build_dashboard.py"
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    dash = mod.build()
    columns = {
        d["name"]: set(tables.sql(d["query"].replace("nyc_taxi.", "")).columns) for d in dash["datasets"]
    }
    for w in dash["pages"][0]["layout"]:
        for q in w["widget"].get("queries", []):
            ds = q["query"]["datasetName"]
            assert ds in columns, (w["widget"]["name"], ds)
            missing = {f["name"] for f in q["query"]["fields"]} - columns[ds]
            assert not missing, (w["widget"]["name"], missing)


def test_table_widgets_carry_the_example_keys():
    """Without these keys Databricks rejected every table ("Invalid widget definition", 2026-12-02)."""
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "build_dashboard", Path(__file__).resolve().parents[1] / "scripts" / "build_dashboard.py"
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    tables = [
        w["widget"]["spec"]
        for w in mod.build()["pages"][0]["layout"]
        if w["widget"].get("spec", {}).get("widgetType") == "table"
    ]
    assert len(tables) == 4
    for t in tables:
        assert {"invisibleColumns", "itemsPerPage", "paginationSize", "withRowNumber"} <= set(t)
    kinds = {
        w["widget"]["spec"]["widgetType"] for w in mod.build()["pages"][0]["layout"] if "spec" in w["widget"]
    }
    assert "bar" not in kinds  # stacked bars added WAPE across models
