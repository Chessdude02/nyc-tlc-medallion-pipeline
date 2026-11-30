"""Unit tests for nyc_taxi.config, plus checks that the bundle YAML uses the same names."""

from pathlib import Path

import pytest
import yaml

from nyc_taxi import config
from nyc_taxi.config import Names, month_file_name

ROOT = Path(__file__).resolve().parents[1]


def load_yaml(rel: str) -> dict:
    return yaml.safe_load((ROOT / rel).read_text(encoding="utf-8"))


def test_default_names():
    n = Names()
    assert n.schema("silver") == "nyc_taxi.silver"
    assert n.table("gold", "zone_hour_demand") == "nyc_taxi.gold.zone_hour_demand"
    assert n.volume_root == "/Volumes/nyc_taxi/raw/tlc"
    assert n.volume_path("/landing/yellow/") == "/Volumes/nyc_taxi/raw/tlc/landing/yellow"


def test_other_catalog():
    assert Names(catalog="demo").table("ml", "features") == "demo.ml.features"


def test_unknown_schema_rejected():
    with pytest.raises(ValueError):
        Names().schema("platinum")


@pytest.mark.parametrize("bad", ["", "a.b"])
def test_bad_table_name_rejected(bad):
    with pytest.raises(ValueError):
        Names().table("gold", bad)


def test_landing_and_replay_folders_do_not_overlap():
    # Auto Loader reads landing/yellow; replay months must not be picked up early (D-17).
    assert not config.FOLDER_REPLAY_YELLOW.startswith(config.FOLDER_LANDING_YELLOW)
    assert not config.FOLDER_LANDING_YELLOW.startswith(config.FOLDER_REPLAY_YELLOW)


def test_month_file_name():
    assert month_file_name(2024, 1) == "yellow_tripdata_2024-01.parquet"
    assert month_file_name(2024, 12, "green") == "green_tripdata_2024-12.parquet"


@pytest.mark.parametrize("year,month", [(2024, 0), (2024, 13), (2008, 5)])
def test_month_file_name_rejects_bad_input(year, month):
    with pytest.raises(ValueError):
        month_file_name(year, month)


def test_bundle_catalog_default_matches_config():
    assert load_yaml("databricks.yml")["variables"]["catalog"]["default"] == config.DEFAULT_CATALOG


def test_bundle_schemas_and_volume_match_config():
    uc = load_yaml("resources/uc.yml")["resources"]
    assert {s["name"] for s in uc["schemas"].values()} == set(config.ALL_SCHEMAS)
    vol = uc["volumes"]["tlc"]
    assert vol["name"] == config.RAW_VOLUME
    assert vol["schema_name"] == "${resources.schemas.raw.name}"
    assert uc["schemas"]["raw"]["name"] == config.SCHEMA_RAW


def test_catalog_not_managed_by_bundle():
    # D-23: the catalogs API fails on Free Edition; the catalog is created once with SQL.
    uc = load_yaml("resources/uc.yml")["resources"]
    assert "catalogs" not in uc
    for key, schema in uc["schemas"].items():
        assert schema["catalog_name"] == "${var.catalog}", key
    assert uc["volumes"]["tlc"]["catalog_name"] == "${var.catalog}"


def test_create_catalog_script_uses_config_name():
    sql = (ROOT / "scripts" / "create_catalog.sql").read_text(encoding="utf-8")
    assert f"CREATE CATALOG IF NOT EXISTS {config.DEFAULT_CATALOG}" in sql
    assert "MANAGED LOCATION" not in sql  # default storage, as measured in Phase 0


def test_uc_objects_cannot_be_destroyed_by_bundle():
    uc = load_yaml("resources/uc.yml")["resources"]
    for kind in ("schemas", "volumes"):
        for key, res in uc[kind].items():
            assert res.get("lifecycle", {}).get("prevent_destroy") is True, f"{kind}.{key}"


def test_dev_target_does_not_rename_resources():
    # D-22: development mode prefixed schemas with dev_<user>_; presets are used instead.
    dev = load_yaml("databricks.yml")["targets"]["dev"]
    assert "mode" not in dev
    presets = dev["presets"]
    assert presets["trigger_pause_status"] == "PAUSED"
    assert not presets.get("name_prefix")


def test_replay_job_is_paused_and_ordered():
    job = load_yaml("resources/replay_job.yml")["resources"]["jobs"]["replay_retrain"]
    assert job["schedule"]["pause_status"] == "PAUSED"
    assert job["max_concurrent_runs"] == 1
    keys = [t["task_key"] for t in job["tasks"]]
    assert keys == ["land_next_month", "landing_inventory", "pipeline_update", "pipeline_report",
                    "build_features", "retrain_evaluate", "batch_score"]
    for prev, task in zip(job["tasks"], job["tasks"][1:], strict=False):
        assert task["depends_on"] == [{"task_key": prev["task_key"]}]
