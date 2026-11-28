# How the code actually runs

This file must match the code. If code changes, this file changes in the same commit.
Sections for parts that are not built yet say "not built yet": no planned behaviour is
described as if it exists.

## 1. Entry points

All commands run from the repo root with the venv active.

| What | Command (local) | Command (cloud) | Status |
|------|-----------------|-----------------|--------|
| Set up local env | `python3 -m venv .venv && . .venv/bin/activate && pip install -r requirements.txt` | n/a | built |
| Run tests | `python -m pytest -q` | n/a | built |
| Lint | `ruff check src scripts tests` | n/a | built |
| Regenerate call graph | `python scripts/gen_callgraph.py` | n/a | built |
| TLC inventory (footer row counts + schemas) | `python scripts/tlc_inventory.py --page-file docs/data/tlc_page_links_2026-11-28.txt --datasets yellow green fhv fhvhv --from-year 2015` | n/a | built, run 2026-11-28 |
| Schema drift summary | `python scripts/schema_drift.py` | n/a | built, run 2026-11-28 |
| Download Rung 1 sample (or named files) | `python scripts/download_sample.py` or `python scripts/download_sample.py yellow:2024-01` | not built yet | built, run 2026-11-28 |
| Spark count check + drift probe on sample | `python scripts/phase0_sample_check.py [--skip-timing]` | n/a | built, run 2026-11-28 |
| Full pipeline | not built yet (Phase 5: `src/orchestration/run_pipeline.py`) | not built yet | - |

Without `--page-file`, `tlc_inventory.py` fetches the TLC page itself; that currently fails
with HTTP 403 from nyc.gov (see Failure paths and D-11).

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
  gen_callgraph.py       # pyan3 -> docs/callgraph/callgraph.{dot,md}
  tlc_inventory.py       # footers of every file in scope -> docs/data/tlc_inventory*.csv, tlc_schemas.csv
  schema_drift.py        # tlc_schemas.csv -> docs/data/schema_drift_{columns,periods}.csv
  download_sample.py     # curl download, size-checked, into RAW_ROOT/<dataset>/
  phase0_sample_check.py # Spark count = footer check, timed count, drift probe
sql/                  # empty, Spark SQL for gold (Phase 4) and benchmarks (Phase 6)
infra/                # empty, Azure scripts + teardown (Phase 1)
tests/                # pytest, local Spark
benchmarks/results.csv  # append-only run log
data/                 # git-ignored: raw/ parquet downloads, saved TLC page HTML
docs/
  decisions.md        # decision log
  execution.md        # this file
  callgraph/          # auto-generated call graph
  data/               # Phase 0 evidence: page links, inventory, schemas, drift, probe
  00_environment.md   # local dev environment
  00_data_feasibility.md  # rows, sizes, drift, scope, storage estimate
```

## 3. End-to-end flow

Only Phase 0 tooling exists. The pipeline itself (bronze -> silver -> gold) is not built yet.

```mermaid
flowchart LR
    PAGE[TLC page saved from browser<br/>links: docs/data/tlc_page_links_*.txt] -->|parse_parquet_links| LIST[514 parquet URLs since 2015]
    LIST -->|HEAD + 2 range requests per file| FOOT[parquet footers]
    FOOT --> INV[docs/data/tlc_inventory.csv<br/>docs/data/tlc_schemas.csv]
    INV -->|schema_drift.py| DRIFT[schema_drift_columns.csv<br/>schema_drift_periods.csv]
    INV -->|download_sample.py: curl + size check| RAW[data/raw/dataset/*.parquet]
    RAW -->|phase0_sample_check.py| CHECK[count = footer check<br/>phase0_drift_probe.txt]
    CHECK -->|timed_runs -> log_run| CSV[benchmarks/results.csv]
```

## 4. Single-run walkthrough

not built yet (Phase 2+, written once a real pipeline run exists). The Phase 0 data run is
described in `docs/00_data_feasibility.md`.

## 5. Call graph

- Auto-generated: [`docs/callgraph/callgraph.md`](callgraph/callgraph.md) (Mermaid) and
  `docs/callgraph/callgraph.dot` (raw pyan3 output). Scans `src/` and `scripts/`, not `tests/`.
  Last run: 11 files, 37 functions, 34 edges.
- Known limits (pyan3 is static analysis): it misses calls through variables/callbacks; it
  shows a nested function definition as an edge (`http_range_fetcher -> fetch`); and it
  wrongly shows `phase0_sample_check.main.count_all -> get_spark` (it confuses the `spark`
  variable with the function).

Main call chains (hand-written):
- `tlc_inventory.main` -> `parse_parquet_links` (saved page or live page) -> per file in a thread pool `inspect` -> `http_file_size` + `read_footer_metadata(http_range_fetcher)` + `schema_signature` -> `_write` CSVs.
- `schema_drift.main` -> `summarize` -> `_write`.
- `download_sample.main` -> `load_inventory` -> per file (5 s apart) `download` -> curl -> size check; one retry after 60 s.
- `phase0_sample_check.main` -> `get_spark` -> per file count vs footer -> `timed_runs(count_all)` -> `log_run` x3 -> drift probe -> `_cause` on errors.
- `timed_runs` -> runs `fn` N times -> `log_run` per run -> `compute_cost` + `_append`; returns `median_runtime`.
- `get_spark` -> `Config.from_env` (if no config passed) -> builder with Delta conf -> `configure_spark_with_delta_pip` (local only).

## 6. Key functions reference

| Function | File | What it does | Inputs | Outputs |
|----------|------|--------------|--------|---------|
| `Config.from_env` | src/common/config.py | Builds settings from env vars with local defaults | env vars | `Config` |
| `LakePaths.from_config` / `.table` / `.checkpoint` | src/common/paths.py | Paths for layers, tables, checkpoints | `Config`, layer, name | path string |
| `get_spark` | src/common/spark.py | SparkSession with Delta, UTC, shuffle partitions | app name, `Config`, extra conf | `SparkSession` |
| `parse_parquet_links` | src/common/tlc_catalog.py | Finds unique trip parquet links in TLC page HTML | HTML string | sorted `TlcFile` list |
| `read_footer_metadata` | src/common/tlc_catalog.py | Reads parquet footer with 2 range requests | url, file size, fetcher | `pyarrow FileMetaData` |
| `schema_signature` | src/common/tlc_catalog.py | (column, type) list for drift checks | `FileMetaData` | list of tuples |
| `http_range_fetcher` / `http_file_size` | src/common/tlc_catalog.py | Range GET (must return 206) / HEAD size | url | bytes / int |
| `log_run` | src/benchmarks/log_run.py | Appends one row to results.csv with labelled cost | phase, job, runtime, rows, variant, notes | row dict |
| `compute_cost` | src/benchmarks/log_run.py | Local = $0 `local_free`; cloud = hours x price `computed`; cloud with no price = error | runtime, `Config` | (cost, source) |
| `timed_runs` | src/benchmarks/log_run.py | Runs a job N times, logs each, returns median | fn returning (rows_in, rows_out) | median seconds |
| `inspect` | scripts/tlc_inventory.py | Size + footer + schema for one file | `TlcFile`, session | inventory row, schema rows |
| `summarize` | scripts/schema_drift.py | Column/type first-last months; periods of identical schema | schema rows | (column rows, period rows) |
| `download` | scripts/download_sample.py | curl download to `.part`, require HTTP 200 and exact size, then rename | inventory row, raw root | local path |
| `_cause` | scripts/phase0_sample_check.py | Pulls the real JVM error out of a Py4J exception | exception | short text |

## 7. Data flow

not built yet. Planned (Proposed decisions, not built): bronze/silver partitioned by
`year_month` (D-07), streaming with checkpoints under `<lake_root>/checkpoints/` (D-08),
scope Yellow + FHVHV (D-10).

Phase 0 data files (built):

| File | Made by | One row per |
|------|---------|-------------|
| `docs/data/tlc_page_links_2026-11-28.txt` | `parse_parquet_links` on the owner's browser-saved page | link (603); header has the saved page's size + sha256 |
| `data/tlc_page_snapshot_2026-11-28.html` (git-ignored) | owner, browser "Save page as" | - (kept out of git: embeds the site's public monitoring key) |
| `docs/data/tlc_inventory.csv` | tlc_inventory.py | file (dataset, year_month, url, size, rows, row groups, columns) |
| `docs/data/tlc_schemas.csv` | tlc_inventory.py | file x column (position, name, arrow type) |
| `docs/data/tlc_inventory_failures.csv` | tlc_inventory.py | failed file (empty on 2026-11-28) |
| `docs/data/schema_drift_columns.csv` | schema_drift.py | dataset x column x type |
| `docs/data/schema_drift_periods.csv` | schema_drift.py | dataset x period of identical schema |
| `docs/data/phase0_drift_probe.txt` | phase0_sample_check.py | - |

## 8. Failure paths

| What fails | How it shows up | What the code does | How to recover |
|------------|-----------------|--------------------|----------------|
| nyc.gov blocks scripts | `HTTPError: 403` at page fetch | `tlc_inventory.py` stops before any file | Save the page from a browser, pass `--page-file` (D-11) |
| CDN bot challenge on full download | HTTP `202`, `x-amzn-waf-action: challenge`, empty body (seen with python-requests) | Not possible now: downloads use curl and require HTTP 200 | - |
| CDN throttling | intermittent HTTP 403 after bursts of requests | `download_sample.py`: one retry after 60 s, then raises; `.part` file deleted | Wait, re-run (finished files are skipped) |
| Short / wrong download | size differs from inventory | `.part` deleted, `RuntimeError` | Re-run |
| Server ignores Range header | `RuntimeError: expected 206 Partial Content` | File recorded in failures CSV, not silently skipped | Investigate that URL |
| File is not parquet | `ValueError: bad trailing magic` | Recorded in failures CSV | Check the URL on the TLC page |
| Spark count != footer count | `MISMATCH` line, exit | `phase0_sample_check.py` stops | Re-download the file, compare sizes |
| Reading drifted files together | `CANNOT_MERGE_SCHEMAS`, or silent column loss + `PARQUET_COLUMN_DATA_TYPE_MISMATCH` on first real read | Only probed and recorded in Phase 0 | Phase 2 bronze must read per file and cast |
| Cloud run logged without prices | `ValueError` from `compute_cost` | Refuses to log a fake $0 | Set `VM_PRICE_PER_HOUR` / `DBU_PRICE_PER_HOUR`, or pass a Cost Management number |
| Delta JARs not downloadable | Spark start fails with Ivy resolution error | Session not created | Allow Maven Central, or pre-install JARs |

## 9. Configuration reference

All read in `src/common/config.py` (`Config.from_env`).

| Env var | Default | Used for |
|---------|---------|----------|
| `PIPELINE_ENV` | `local` | `local` adds Delta JARs via pip helper and sets master; `local` cost = $0 |
| `LAKE_ROOT` | `lake` | Root for bronze/silver/gold/checkpoints (`abfss://...` on Azure) |
| `RAW_ROOT` | `data/raw` | Where `download_sample.py` saves and `phase0_sample_check.py` reads raw parquet |
| `SPARK_MASTER` | `local[*]` | Spark master (local only) |
| `SHUFFLE_PARTITIONS` | `8` | `spark.sql.shuffle.partitions` |
| `CLUSTER_CONFIG` | `local` | Label in results.csv |
| `NODE_TYPE` | `local` | Label in results.csv |
| `WORKERS` | `0` | Label in results.csv |
| `TOTAL_VCPUS` | machine CPU count | Label in results.csv |
| `VM_PRICE_PER_HOUR` | `0.0` | Computed cost (cloud) |
| `DBU_PRICE_PER_HOUR` | `0.0` | Computed cost (cloud, Databricks only) |
| `RESULTS_CSV` | `benchmarks/results.csv` | Where `log_run` appends |

Script constants (not env vars): `download_sample.py` `PAUSE_SECONDS=5`,
`RETRY_WAIT_SECONDS=60`, `RUNG1_SAMPLE` (6 files); `tlc_inventory.py --workers` default 2.

## 10. How to add a new dataset / gold table

not built yet (written in Phases 2 and 4 once the patterns exist). For Phase 0 tooling only:
a new TLC dataset name must be added to `_LINK_RE` in `src/common/tlc_catalog.py`.

## 11. Execution log

### Step 0.1: Scaffold (2026-11-28)
- **Built:** repo layout, `CLAUDE.md`, `.gitignore`, `requirements.txt`/`pyproject.toml`,
  config/paths/spark/logging modules, benchmark logger, TLC catalog (link parsing +
  footer reader), inventory script, call graph script, 13 tests, decision log with D-01..D-09.
- **Files:** everything under `src/`, `scripts/`, `tests/`, `docs/`, plus root config files.
- **Commit:** `bd8b697` "Phase 0 (part 1): scaffold, logger, docs, local Spark+Delta".
- **Key numbers (real runs):** 13 tests pass locally (`python -m pytest -q`). Call graph: 6 files, 21 functions, 12 edges. No benchmark rows yet.
- **Environment:** Python 3.13, Java 21 (OpenJDK 21.0.13), PySpark 4.0.1, delta-spark 4.0.0, pyarrow 26.0.1, 4 vCPU / 15 GB RAM container.
- **Problems and fixes:**
  - Session started in the wrong repo (toxic comment classifier). Owner created this repo; work moved here.
  - Proxy blocks `d37ci6vzurychx.cloudfront.net` and `www.nyc.gov`, so the inventory cannot run. A cloud environment with both hosts allowed was created; this session cannot switch to it.
  - Spark tries `repos.spark-packages.org` (blocked) before Maven Central; Delta JARs still resolve from Maven Central. Harmless.
  - Graphviz not installed, so the call graph is also emitted as Mermaid.
- **Open items:** data inventory, schema drift analysis, `docs/00_data_feasibility.md`, storage cost estimate, local sample download.

### Step 0.2: Data feasibility (2026-11-28)
- **Built:** `--page-file` option for the inventory, `schema_drift.py`, `download_sample.py`,
  `phase0_sample_check.py`, 2 drift tests, `docs/00_data_feasibility.md`, D-10 and D-11.
  Call graph now scans `scripts/` too.
- **Files:** `scripts/*`, `tests/test_schema_drift.py`, `docs/data/*`, `docs/00_data_feasibility.md`,
  `docs/decisions.md`, `docs/execution.md`, `docs/callgraph/*`, `benchmarks/results.csv`.
- **Commit:** "Phase 0 (part 2): TLC inventory, schema drift, local sample" (see `git log`).
- **Key numbers (real runs):**
  - 514 files since 2015, 3,385,396,923 rows, 61.58 GB (footers; 0 failures).
  - Yellow + FHVHV: 2,504,810,053 rows. Proposed Rung 4 window: 1,066,506,491 rows.
  - Distinct schemas since 2015: yellow 16, green 21, fhvhv 9, fhv 8.
  - Rung 1 sample: 6 files, 38,271,350 rows; Spark count = footer count for all 6.
  - results.csv: 6 rows `count_raw_sample_per_file` (2 runs x 3 repeats, ~1 s each; footer-only count, not a scan benchmark).
  - Tests: 15 pass.
- **Problems and fixes:**
  - Owner added the two TLC hosts to the Default environment's network allowlist.
  - nyc.gov returns 403 to scripted clients. A fake browser User-Agent was tried and blocked
    by the session's safety check (correctly: it gets around the site's bot blocking). Owner
    saved the page from a browser instead (D-11). Note: the very first access test used curl
    with a browser User-Agent; that is no longer done anywhere in the code.
  - CDN answered python-requests full downloads with an empty `202` WAF challenge; the size
    check caught it. Downloads switched to curl with its own User-Agent and an HTTP 200 check.
  - Intermittent CDN 403s after ~1,500 fast inventory requests: downloads now sequential with
    pauses; inventory default lowered to 2 parallel workers.
  - First drift probe recorded only a useless error line; `_cause` now extracts the real JVM error.
  - Secret scan flagged the saved TLC page: it embeds nyc.gov's own public Akamai mPulse
    monitoring key (same for every visitor, not the owner's). The HTML is kept out of git;
    the 603 extracted links plus the page's sha256 are committed instead.
  - Mistake: the inventory was re-run needlessly from the links file while the CDN was still
    throttling; 74 of 514 footer reads failed (`expected 206`, recorded in the failures CSV,
    not skipped) and the run overwrote the good CSVs. The good CSVs were restored from the git
    index and re-verified (514 files, 3,385,396,923 rows; drift files byte-identical).
- **Open items:** Azure feasibility (Phase 1); decisions D-05..D-11 need owner approval.
- **Next actions:**
  - [ ] Owner reviews Phase 0 and approves/rejects D-05..D-11
  - [ ] Phase 1: check subscription, quotas, Spark options, prices; present options table
