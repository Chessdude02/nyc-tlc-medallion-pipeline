import csv

import pytest

from src.benchmarks.log_run import (
    RESULT_COLUMNS,
    compute_cost,
    log_run,
    median_runtime,
    timed_runs,
)
from src.common.config import Config


def _rows(path):
    with open(path) as f:
        return list(csv.DictReader(f))


def test_log_run_appends_with_exact_columns(results_cfg):
    log_run("p0", "q1", 1.5, rows_in=10, rows_out=8, cfg=results_cfg)
    log_run("p0", "q1", 2.5, cfg=results_cfg)
    with open(results_cfg.results_csv) as f:
        header = f.readline().strip().split(",")
    assert header == RESULT_COLUMNS
    rows = _rows(results_cfg.results_csv)
    assert len(rows) == 2
    assert rows[0]["cost_source"] == "local_free" and rows[0]["cost_usd"] == "0.0"
    assert rows[0]["run_id"] != rows[1]["run_id"]


def test_cloud_cost_is_computed_and_labelled():
    cfg = Config(env="azure", vm_price_per_hour=0.40, dbu_price_per_hour=0.20)
    cost, source = compute_cost(1800, cfg)
    assert source == "computed"
    assert cost == pytest.approx(0.30)


def test_cloud_run_without_prices_is_refused():
    with pytest.raises(ValueError):
        compute_cost(60, Config(env="azure"))


def test_bad_cost_source_is_refused(results_cfg):
    with pytest.raises(ValueError):
        log_run("p0", "q", 1.0, cfg=results_cfg, cost_usd=1.0, cost_source="guess")


def test_median_and_drop_first():
    assert median_runtime([9.0, 1.0, 2.0, 3.0]) == 2.5
    assert median_runtime([9.0, 1.0, 2.0, 3.0], drop_first=True) == 2.0


def test_timed_runs_logs_every_repeat(results_cfg):
    med = timed_runs(lambda: (5, 5), "p0", "noop", repeats=3, cfg=results_cfg)
    rows = _rows(results_cfg.results_csv)
    assert len(rows) == 3
    assert [r["notes"].split(";")[0] for r in rows] == ["repeat 1/3", "repeat 2/3", "repeat 3/3"]
    assert med >= 0
