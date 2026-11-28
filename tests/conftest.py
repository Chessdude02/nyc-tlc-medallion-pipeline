import pytest

from src.common.config import Config
from src.common.spark import get_spark


@pytest.fixture(scope="session")
def spark(tmp_path_factory):
    warehouse = tmp_path_factory.mktemp("warehouse")
    cfg = Config(spark_master="local[2]", shuffle_partitions=2)
    s = get_spark("tests", cfg, {"spark.sql.warehouse.dir": str(warehouse)})
    yield s
    s.stop()


@pytest.fixture
def results_cfg(tmp_path):
    """Config that writes benchmark rows to a temp CSV, never the real one."""
    return Config(results_csv=str(tmp_path / "results.csv"))
