"""Append-only benchmark logger.

Every timed job or query writes ONE row to benchmarks/results.csv through this
module. The CSV is never edited by hand. Medians are computed from the CSV later,
so every reported number can be traced back to its raw rows.

Cost labelling rules (see CLAUDE.md):
- cost_source="azure_cost_mgmt": a number copied from Azure Cost Management.
- cost_source="computed": runtime_hours x (VM $/hr + DBU $/hr). Price source and
  date must be written in the phase doc.
- cost_source="local_free": run on a laptop/container, costs no cloud credit.
"""

from __future__ import annotations

import csv
import os
import statistics
import time
import uuid
from datetime import datetime, timezone
from typing import Callable

from src.common.config import Config

RESULT_COLUMNS = [
    "run_id",
    "timestamp",
    "phase",
    "job_or_query",
    "rows_in",
    "rows_out",
    "cluster_config",
    "node_type",
    "workers",
    "total_vcpus",
    "shuffle_partitions",
    "optimization_variant",
    "runtime_seconds",
    "cost_usd",
    "cost_source",
    "notes",
]

VALID_COST_SOURCES = {"azure_cost_mgmt", "computed", "local_free"}


def compute_cost(runtime_seconds: float, cfg: Config) -> tuple[float, str]:
    """Return (cost_usd, cost_source) from runtime and configured hourly prices."""
    if cfg.env == "local":
        return 0.0, "local_free"
    hourly = cfg.vm_price_per_hour + cfg.dbu_price_per_hour
    if hourly <= 0:
        raise ValueError(
            "Cloud run without VM_PRICE_PER_HOUR/DBU_PRICE_PER_HOUR set: refusing to log "
            "a cost of 0. Set the prices or pass cost_usd from Azure Cost Management."
        )
    return round(runtime_seconds / 3600.0 * hourly, 6), "computed"


def log_run(
    phase: str,
    job_or_query: str,
    runtime_seconds: float,
    rows_in: int | None = None,
    rows_out: int | None = None,
    optimization_variant: str = "baseline",
    notes: str = "",
    cfg: Config | None = None,
    cost_usd: float | None = None,
    cost_source: str | None = None,
) -> dict:
    """Append one row to results.csv and return it."""
    cfg = cfg or Config.from_env()
    if cost_usd is None:
        cost_usd, cost_source = compute_cost(runtime_seconds, cfg)
    if cost_source not in VALID_COST_SOURCES:
        raise ValueError(f"cost_source must be one of {sorted(VALID_COST_SOURCES)}")

    row = {
        "run_id": uuid.uuid4().hex[:12],
        "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "phase": phase,
        "job_or_query": job_or_query,
        "rows_in": "" if rows_in is None else int(rows_in),
        "rows_out": "" if rows_out is None else int(rows_out),
        "cluster_config": cfg.cluster_config,
        "node_type": cfg.node_type,
        "workers": cfg.workers,
        "total_vcpus": cfg.total_vcpus,
        "shuffle_partitions": cfg.shuffle_partitions,
        "optimization_variant": optimization_variant,
        "runtime_seconds": round(float(runtime_seconds), 3),
        "cost_usd": cost_usd,
        "cost_source": cost_source,
        "notes": notes,
    }
    _append(cfg.results_csv, row)
    return row


def _append(path: str, row: dict) -> None:
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    new_file = not os.path.exists(path) or os.path.getsize(path) == 0
    with open(path, "a", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=RESULT_COLUMNS)
        if new_file:
            writer.writeheader()
        writer.writerow(row)


def median_runtime(runtimes: list[float], drop_first: bool = False) -> float:
    """Median of repeated runs. drop_first removes a cold-cache first run."""
    values = runtimes[1:] if drop_first else runtimes
    if not values:
        raise ValueError("need at least one runtime after dropping")
    return statistics.median(values)


def timed_runs(
    fn: Callable[[], tuple[int | None, int | None]],
    phase: str,
    job_or_query: str,
    repeats: int = 3,
    drop_first: bool = False,
    optimization_variant: str = "baseline",
    notes: str = "",
    cfg: Config | None = None,
) -> float:
    """Run fn `repeats` times, log every run, return the median runtime.

    fn must return (rows_in, rows_out). Each run is its own CSV row, tagged with
    'repeat i/n', so the median can be recomputed from the raw rows.
    """
    runtimes = []
    for i in range(1, repeats + 1):
        start = time.perf_counter()
        rows_in, rows_out = fn()
        elapsed = time.perf_counter() - start
        runtimes.append(elapsed)
        tag = f"repeat {i}/{repeats}"
        if drop_first and i == 1:
            tag += "; cold run, dropped from median"
        log_run(
            phase, job_or_query, elapsed, rows_in, rows_out, optimization_variant,
            f"{tag}; {notes}".strip("; "), cfg,
        )
    return median_runtime(runtimes, drop_first)
