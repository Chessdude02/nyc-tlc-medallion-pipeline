from src.common.config import Config
from src.common.paths import LakePaths


def test_defaults_are_local():
    cfg = Config()
    assert cfg.env == "local" and cfg.lake_root == "lake"


def test_env_overrides(monkeypatch):
    monkeypatch.setenv("PIPELINE_ENV", "azure")
    monkeypatch.setenv("LAKE_ROOT", "abfss://x@acct.dfs.core.windows.net/")
    monkeypatch.setenv("SHUFFLE_PARTITIONS", "64")
    cfg = Config.from_env()
    paths = LakePaths.from_config(cfg)
    assert cfg.shuffle_partitions == 64
    assert paths.table("bronze", "trips") == "abfss://x@acct.dfs.core.windows.net/bronze/trips"
    assert paths.checkpoint("silver_trips").endswith("/checkpoints/silver_trips")
