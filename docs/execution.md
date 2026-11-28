# How the code actually runs

This file must match the code. If code changes, this file changes in the same commit.
Sections for parts that are not built yet say "not built yet": no planned behaviour is
described as if it exists.

## 1. Entry points

| What | Command (local) | Command (cloud) | Status |
|------|-----------------|-----------------|--------|
| Set up local env | `python3 -m venv .venv && . .venv/bin/activate && pip install -r requirements.txt` | n/a | built |
| Run tests | `python -m pytest -q` | n/a | built |
| Lint | `ruff check src scripts tests` | n/a | built |
| Regenerate call graph | `python scripts/gen_callgraph.py` | n/a | built |
| TLC data inventory (footer row counts) | `python scripts/tlc_inventory.py --datasets yellow green fhv fhvhv --from-year 2015` | n/a | built, **not yet run** (network blocked, see Execution log) |
| Full pipeline | not built yet (Phase 5: `src/orchestration/run_pipeline.py`) | not built yet | - |

## 2. Folder layout

```
src/
  common/
    config.py         # Config dataclass, all settings read from env vars
    paths.py          # LakePaths: where each layer/table/checkpoint lives
    spark.py          # get_spark(): SparkSession with Delta enabled
    logging_utils.py  # get_logger()
    tlc_catalog.py    # parse TLC page links, read parquet footers via HTTP range requests
  benchmarks/
    log_run.py        # the ONLY writer of benchmarks/results.csv
  bronze/ silver/ gold/ orchestration/   # empty, filled in Phases 2-5
scripts/
  gen_callgraph.py    # pyan3 -> docs/callgraph/callgraph.{dot,md}
  tlc_inventory.py    # Phase 0 inventory -> docs/data/*.csv
sql/                  # empty, Spark SQL for gold (Phase 4) and benchmarks (Phase 6)
infra/                # empty, Azure scripts + teardown (Phase 1)
tests/                # pytest, local Spark
benchmarks/results.csv  # append-only run log (header only so far)
docs/
  decisions.md        # decision log
  execution.md        # this file
  callgraph/          # auto-generated call graph
  00_environment.md   # local dev environment
```

## 3. End-to-end flow

Only the Phase 0 tooling exists. The pipeline flow (bronze -> silver -> gold) is not built yet.

```mermaid
flowchart LR
    TLC[TLC trip record page] -->|parse_parquet_links| LIST[list of parquet URLs]
    LIST -->|HEAD + 2 range requests per file| FOOT[parquet footers]
    FOOT -->|read_footer_metadata| INV[docs/data/tlc_inventory.csv<br/>docs/data/tlc_schemas.csv]
    JOB[any timed job] -->|log_run| CSV[benchmarks/results.csv]
```

## 4. Single-run walkthrough

not built yet (Phase 2+, written once a real run exists).

## 5. Call graph

- Auto-generated: [`docs/callgraph/callgraph.md`](callgraph/callgraph.md) (Mermaid) and
  `docs/callgraph/callgraph.dot` (raw pyan3 output). Scans `src/` only, not `scripts/` or `tests/`.
- Known limit: pyan3 is static analysis. It misses calls through variables/callbacks, and it
  shows a nested function definition as an edge (`http_range_fetcher -> fetch` is a definition,
  not a call).

Main call chains (hand-written):
- `timed_runs` -> runs `fn` N times -> `log_run` per run -> `compute_cost` + `_append`; returns `median_runtime`.
- `get_spark` -> `Config.from_env` (if no config passed) -> builder with Delta conf -> `configure_spark_with_delta_pip` (local only).
- `scripts/tlc_inventory.py main` -> `parse_parquet_links` -> per file `http_file_size` + `read_footer_metadata(http_range_fetcher)` -> `schema_signature` -> CSVs.

## 6. Key functions reference

| Function | File | What it does | Inputs | Outputs |
|----------|------|--------------|--------|---------|
| `Config.from_env` | src/common/config.py | Builds settings from env vars with local defaults | env vars | `Config` |
| `LakePaths.from_config` / `.table` / `.checkpoint` | src/common/paths.py | Paths for layers, tables, checkpoints | `Config`, layer, name | path string |
| `get_spark` | src/common/spark.py | SparkSession with Delta, UTC, shuffle partitions | app name, `Config`, extra conf | `SparkSession` |
| `parse_parquet_links` | src/common/tlc_catalog.py | Finds unique trip parquet links in TLC page HTML | HTML string | sorted `TlcFile` list |
| `read_footer_metadata` | src/common/tlc_catalog.py | Reads parquet footer with 2 range requests | url, file size, fetcher | `pyarrow FileMetaData` |
| `schema_signature` | src/common/tlc_catalog.py | (column, type) list for drift checks | `FileMetaData` | list of tuples |
| `log_run` | src/benchmarks/log_run.py | Appends one row to results.csv with labelled cost | phase, job, runtime, rows, variant, notes | row dict |
| `compute_cost` | src/benchmarks/log_run.py | Local = $0 `local_free`; cloud = hours x price `computed`; cloud with no price = error | runtime, `Config` | (cost, source) |
| `timed_runs` | src/benchmarks/log_run.py | Runs a job N times, logs each, returns median | fn returning (rows_in, rows_out) | median seconds |

## 7. Data flow

not built yet. Planned (Proposed decisions, not built): bronze/silver partitioned by
`year_month` (D-07), streaming with checkpoints under `<lake_root>/checkpoints/` (D-08).

## 8. Failure paths

| What fails | How it shows up | What the code does | How to recover |
|------------|-----------------|--------------------|----------------|
| TLC host blocked / down | `requests` connection error or proxy 403 | `tlc_inventory.py` stops at the page fetch; per-file errors go to `docs/data/tlc_inventory_failures.csv` | Fix network access, re-run (script is read-only and safe to repeat) |
| Server ignores Range header | `RuntimeError: expected 206 Partial Content` | File recorded in failures CSV, not silently skipped | Investigate that URL; do not fall back to full download silently |
| File is not parquet | `ValueError: bad trailing magic` | Recorded in failures CSV | Check the URL on the TLC page |
| Cloud run logged without prices | `ValueError` from `compute_cost` | Refuses to log a fake $0 | Set `VM_PRICE_PER_HOUR` / `DBU_PRICE_PER_HOUR`, or pass Cost Management number |
| Delta JARs not downloadable | Spark start fails with Ivy resolution error | Session not created | Allow Maven Central, or pre-install JARs |

## 9. Configuration reference

All read in `src/common/config.py` (`Config.from_env`).

| Env var | Default | Used for |
|---------|---------|----------|
| `PIPELINE_ENV` | `local` | `local` adds Delta JARs via pip helper and sets master; `local` cost = $0 |
| `LAKE_ROOT` | `lake` | Root for bronze/silver/gold/checkpoints (`abfss://...` on Azure) |
| `RAW_ROOT` | `data/raw` | Downloaded raw TLC files (not used yet) |
| `SPARK_MASTER` | `local[*]` | Spark master (local only) |
| `SHUFFLE_PARTITIONS` | `8` | `spark.sql.shuffle.partitions` |
| `CLUSTER_CONFIG` | `local` | Label in results.csv |
| `NODE_TYPE` | `local` | Label in results.csv |
| `WORKERS` | `0` | Label in results.csv |
| `TOTAL_VCPUS` | machine CPU count | Label in results.csv |
| `VM_PRICE_PER_HOUR` | `0.0` | Computed cost (cloud) |
| `DBU_PRICE_PER_HOUR` | `0.0` | Computed cost (cloud, Databricks only) |
| `RESULTS_CSV` | `benchmarks/results.csv` | Where `log_run` appends |

## 10. How to add a new dataset / gold table

not built yet (written in Phases 2 and 4 once the patterns exist).

## 11. Execution log

### Step 0.1: Scaffold (2026-11-28)
- **Built:** repo layout, `CLAUDE.md`, `.gitignore`, `requirements.txt`/`pyproject.toml`,
  config/paths/spark/logging modules, benchmark logger, TLC catalog (link parsing +
  footer reader), inventory script, call graph script, 13 tests, decision log with D-01..D-09.
- **Files:** everything under `src/`, `scripts/`, `tests/`, `docs/`, plus root config files.
- **Commit:** the commit titled "Phase 0 (part 1): scaffold, logger, docs, local Spark+Delta" (see `git log`).
- **Key numbers (real runs):** 13 tests pass locally (`python -m pytest -q`). Call graph: 6 files, 21 functions, 12 edges. No benchmark rows yet.
- **Environment:** Python 3.13, Java 21 (OpenJDK 21.0.13), PySpark 4.0.1, delta-spark 4.0.0, pyarrow 26.0.1, 4 vCPU / 15 GB RAM container.
- **Problems and fixes:**
  - Session started in the wrong repo (toxic comment classifier). Owner created this repo; work moved here.
  - Proxy blocks `d37ci6vzurychx.cloudfront.net` and `www.nyc.gov`, so the inventory cannot run. A cloud environment with both hosts allowed was created; this session cannot switch to it.
  - Spark tries `repos.spark-packages.org` (blocked) before Maven Central; Delta JARs still resolve from Maven Central. Harmless.
  - Graphviz not installed, so the call graph is also emitted as Mermaid.
- **Open items:** data inventory, schema drift analysis, `docs/00_data_feasibility.md`, storage cost estimate, local sample download.
- **Next actions:**
  - [ ] Get network access to the TLC hosts
  - [ ] Run `scripts/tlc_inventory.py` and commit `docs/data/*.csv`
  - [ ] Write `docs/00_data_feasibility.md` (rows per dataset x year, sizes, 500M/1B check, drift, storage $/month)
  - [ ] Download a 1-3 month sample and read it with local Spark
  - [ ] Phase 0 verification, then STOP for approval
